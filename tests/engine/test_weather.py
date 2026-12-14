"""Live weather: a failed Open-Meteo call is not retried on every request."""

from datetime import date

import pytest

from engine import weather

DAY = date(2026, 12, 14)


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    monkeypatch.setattr(weather, "LIVE_DIR", tmp_path / "live")
    monkeypatch.setattr(weather, "FIXTURE_DIR", tmp_path / "fixtures")
    weather._last_failure.clear()
    yield
    weather._last_failure.clear()


def test_after_a_failed_live_call_the_farm_rests_and_then_tries_again(monkeypatch):
    calls, clock = [], [1000.0]

    def down(*args, **kwargs):
        calls.append(args)
        raise weather.WeatherUnavailable("Open-Meteo did not answer: ConnectTimeout")

    monkeypatch.setattr(weather, "fetch_live", down)
    monkeypatch.setattr(weather.time, "monotonic", lambda: clock[0])
    for _ in range(3):
        with pytest.raises(weather.WeatherUnavailable):
            weather.get_weather("F-00", 53.73, 23.09, DAY, offline=False, today=DAY)
    assert len(calls) == 1
    clock[0] += weather.RETRY_AFTER_SECONDS
    with pytest.raises(weather.WeatherUnavailable):
        weather.get_weather("F-00", 53.73, 23.09, DAY, offline=False, today=DAY)
    assert len(calls) == 2


def test_one_farm_failing_does_not_stop_another_farm_trying(monkeypatch):
    calls = []

    def down(farm_id, *args, **kwargs):
        calls.append(farm_id)
        raise weather.WeatherUnavailable("down")

    monkeypatch.setattr(weather, "fetch_live", down)
    for farm in ("F-00", "F-01", "F-00"):
        with pytest.raises(weather.WeatherUnavailable):
            weather.get_weather(farm, 53.73, 23.09, DAY, offline=False, today=DAY)
    assert calls == ["F-00", "F-01"]
