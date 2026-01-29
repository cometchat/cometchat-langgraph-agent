import os
import pytest
from cometchat_langgraph_agent.weather_tool import get_weather
import json

def test_get_weather_success(monkeypatch):
    # Set a dummy API key
    monkeypatch.setenv("OPENWEATHER_API_KEY", "dummy_key")

    # Mock httpx.get to return a fake response
    class DummyResponse:
        def raise_for_status(self):
            pass
        def json(self):
            return {
                "name": "London",
                "sys": {"country": "GB"},
                "main": {"temp": 10.5, "feels_like": 9.0, "humidity": 80},
                "weather": [{"description": "clear sky"}],
                "wind": {"speed": 5.0}
            }
    def dummy_get(*args, **kwargs):
        return DummyResponse()

    import httpx
    monkeypatch.setattr(httpx, "get", dummy_get)

    result = get_weather.run("London", unit="celsius", tool_call_id="test_id")
    data = json.loads(result.content)
    assert data["location"] == "London"
    assert data["country"] == "GB"
    assert data["unit"] in ("celsius", "fahrenheit")
    assert data.get("tool_call_id") in (None, "test_id")
    assert "temperature" in data
    assert "humidity" in data
    assert "wind_speed" in data
