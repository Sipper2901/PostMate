"""Pakker på vej, pakker der kan hentes, den næste tømmedag og opgaver."""

from __future__ import annotations

from datetime import date
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PostMateEntry
from .entity import PostMateEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PostMateEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    mate = entry.runtime_data
    async_add_entities(
        [Coming(mate, "coming"), Ready(mate, "ready"), Waste(mate, "waste"), Tasks(mate, "tasks")]
    )


class Coming(PostMateEntity, SensorEntity):
    """Alt, der er på vej, også det, der kan hentes."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _wanted: tuple[str, ...] | None = None

    def _names(self) -> list[str]:
        rows = [r for r in self.mate.parcels() if r["status"] != "delivered"]
        if self._wanted:
            rows = [r for r in rows if r["status"] in self._wanted]
        return [r["name"] or r["carrier"] or r["number"] for r in rows]

    @property
    def native_value(self) -> int:
        return len(self._names())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"names": self._names()}


class Ready(Coming):
    _wanted = ("at_pickup_point",)


class Waste(PostMateEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DATE

    def _next(self) -> dict[str, Any] | None:
        return next(iter(self.mate.waste()), None)

    @property
    def native_value(self) -> date | None:
        return date.fromisoformat(row["day"]) if (row := self._next()) else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        row = self._next()
        out = row is not None and row["day"] in self.mate.book.out
        return {"types": row["what"] if row else [], "out": out}


class Tasks(PostMateEntity, SensorEntity):
    """Opgaver, der ikke er lavet. Kan bruges i automatiseringer."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int:
        return sum(not task["done"] for task in self.mate.book.tasks.values())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        due, today = self.mate.due(), self.mate.today.isoformat()
        people: dict[str, int] = {}
        for task in self.mate.book.tasks.values():
            for who in self.mate.turn(task) if not task["done"] else ():
                people[who] = people.get(who, 0) + 1
        return {
            "due": len(due),
            "overdue": sum(task["day"] < today for task in due),
            "names": [task["text"] for task in due],
            "people": people,
        }
