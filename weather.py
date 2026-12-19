"""Optional city weather lookup and fabric weight filtering using Open-Meteo."""
from dataclasses import dataclass
import httpx
import config as C


class WeatherUnavailable(RuntimeError):
    pass


class CityNotFound(ValueError):
    pass


@dataclass(frozen=True)
class Weather:
    location: str
    temperature_c: float
    precipitation_mm: float


def get_city_weather(city: str) -> Weather:
    """Resolve a city in India and fetch current modeled weather conditions."""
    try:
        with httpx.Client(timeout=C.WEATHER_TIMEOUT_SECONDS) as client:
            response = client.get("https://geocoding-api.open-meteo.com/v1/search",
                                  params={"name": city, "countryCode": "IN", "count": 1})
            response.raise_for_status()
            places = response.json().get("results", [])
            if not places:
                raise CityNotFound("City not found in India. Try a nearby larger city.")
            place = places[0]
            response = client.get("https://api.open-meteo.com/v1/forecast", params={
                "latitude": place["latitude"], "longitude": place["longitude"],
                "current": "temperature_2m,precipitation"})
            response.raise_for_status()
            current = response.json()["current"]
            location = ", ".join(str(place[k]) for k in ("name", "admin1", "country") if place.get(k))
            return Weather(location, float(current["temperature_2m"]), float(current["precipitation"]))
    except CityNotFound:
        raise
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise WeatherUnavailable("Weather service is unavailable. Try again or disable weather filtering.") from exc


def weather_allows(garment, weather: Weather) -> bool:
    """Keep items with unknown fabric weight. Rain protection is not inferred."""
    gsm = garment.fabric_weight_gsm
    if gsm is None:
        return True
    if weather.temperature_c >= C.WEATHER_HOT_C:
        return gsm <= C.WEATHER_HOT_MAX_GSM
    if weather.temperature_c <= C.WEATHER_COOL_C:
        return gsm >= C.WEATHER_COOL_MIN_GSM
    return True
