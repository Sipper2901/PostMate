"""Fælles testopsætning."""

import pytest

import custom_components  # noqa: F401  (skal hentes herfra, før testmiljøets egen mappe)


@pytest.fixture(autouse=True)
def _custom(request):
    request.getfixturevalue("enable_custom_integrations")
    yield


@pytest.fixture(autouse=True)
def _photos(monkeypatch, tmp_path):
    """Hver test har sin egen mappe til billeder, så to på samme tid ikke rydder op hos hinanden."""
    monkeypatch.setattr("custom_components.postmate.coordinator.FILES", str(tmp_path / "photos"))
