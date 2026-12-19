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
