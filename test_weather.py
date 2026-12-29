from types import SimpleNamespace
from weather import Weather, weather_allows


def test_weather_fabric_filter():
    hot = Weather("Palakkad", 34, 0)
    cool = Weather("Palakkad", 16, 0)
    assert weather_allows(SimpleNamespace(fabric_weight_gsm=120), hot)
    assert not weather_allows(SimpleNamespace(fabric_weight_gsm=300), hot)
    assert not weather_allows(SimpleNamespace(fabric_weight_gsm=120), cool)
    assert weather_allows(SimpleNamespace(fabric_weight_gsm=300), cool)
    assert weather_allows(SimpleNamespace(fabric_weight_gsm=None), hot)


def test_weather_season_fallback_filter():
    hot = Weather("Palakkad", 34, 0)
    cool = Weather("Delhi", 11, 0)
    summer_top = SimpleNamespace(
        fabric_weight_gsm=None, weather_season="Summer", category="top", sleeve_type="short"
    )
    winter_jacket = SimpleNamespace(
        fabric_weight_gsm=None, weather_season="Winter", category="outerwear", sleeve_type="long"
    )
    assert weather_allows(summer_top, hot)
    assert not weather_allows(summer_top, cool)
    assert weather_allows(winter_jacket, cool)
    assert not weather_allows(winter_jacket, hot)
