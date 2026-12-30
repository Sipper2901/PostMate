"""Opgaverne som en almindelig huskeliste, så tale, kort og automatiseringer kan bruge dem."""

from __future__ import annotations

from datetime import date, datetime

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .book import BookError
from .const import DOMAIN
from .coordinator import PostMateEntry
from .entity import PostMateEntity
from .fields import NOW


async def async_setup_entry(
    hass: HomeAssistant, entry: PostMateEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([TaskList(entry.runtime_data, "tasks")])


class TaskList(PostMateEntity, TodoListEntity):
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DUE_DATE_ON_ITEM
        | TodoListEntityFeature.SET_DUE_DATETIME_ON_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    @property
    def todo_items(self) -> list[TodoItem]:
        done, still = TodoItemStatus.COMPLETED, TodoItemStatus.NEEDS_ACTION
        return [
            TodoItem(
                uid=task["id"],
                summary=task["text"],
                status=done if task["done"] else still,
                due=self.mate.at(task) or (task["day"] and date.fromisoformat(task["day"])),
                description=task["note"] or None,
            )
            for task in self.mate.book.all_tasks()
        ]

    @property
    def _by(self) -> str:
        return self.mate.person(self._context.user_id if self._context else None)

    async def async_create_todo_item(self, item: TodoItem) -> None:
        raw = {"text": item.summary, "note": item.description, **_due(item)}
        try:
            keys = await self.mate.save_task(raw, self._by)
            if item.status == TodoItemStatus.COMPLETED:
                await self.mate.move_task(keys[0], "done", self._by)
        except BookError as err:
            raise _refuse(err) from err

    async def async_update_todo_item(self, item: TodoItem) -> None:
        key = str(item.uid)
        try:
            task = self.mate.book.task(key)
            raw = {**task, "id": key, "text": item.summary, "note": item.description}
            due = _due(item)
            if task["time"] == NOW and due["day"] == task["day"] and not due["time"]:
                due["time"] = NOW  # listen kan kun vise dagen, så det haster stadig
            await self.mate.save_task({**raw, **due}, self._by)
            done = item.status == TodoItemStatus.COMPLETED
            if done != bool(task["done"]):
                await self.mate.move_task(key, "done" if done else "open", self._by)
        except BookError as err:
            raise _refuse(err) from err

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        for key in uids:
            self.mate.book.tasks.pop(key, None)
        await self.mate.changed()


def _due(item: TodoItem) -> dict[str, str]:
    """Dagen, og klokkeslættet, hvis der er et."""
    when = item.due
    if isinstance(when, datetime):
        when = dt_util.as_local(when)
        return {"day": when.date().isoformat(), "time": f"{when:%H:%M}"}
    return {"day": when.isoformat() if when else "", "time": ""}


def _refuse(err: BookError) -> ServiceValidationError:
    return ServiceValidationError(translation_domain=DOMAIN, translation_key=str(err))
