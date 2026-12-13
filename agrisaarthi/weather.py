"""Weather for the farmer's town, from Open-Meteo (free, no key needed)."""
import requests


def get_weather(place):
    """Return today's weather, or None if the place is unknown or there is no internet."""
    if not place:
        return None
    try:
        found = requests.get("https://geocoding-api.open-meteo.com/v1/search", timeout=6,
                             params={"name": place, "count": 1, "countryCode": "IN"}).json().get("results")
        if not found:
            return None
        data = requests.get("https://api.open-meteo.com/v1/forecast", timeout=6, params={
            "latitude": found[0]["latitude"], "longitude": found[0]["longitude"], "timezone": "auto",
            "current": "temperature_2m,relative_humidity_2m", "daily": "precipitation_sum", "forecast_days": 2}).json()
        return {"place": found[0]["name"],
                "temperature": data["current"]["temperature_2m"],
                "humidity": data["current"]["relative_humidity_2m"],
                "rain_mm": round(sum(data["daily"]["precipitation_sum"]), 1)}
    except (requests.RequestException, KeyError, ValueError, TypeError):
        return None


def weather_tips(weather):
    """Simple rules. Returns the names of sentences in knowledge_base/advice.yaml."""
    if not weather:
        return []
    tips = ["rain_soon" if weather["rain_mm"] >= 2 else "no_rain"]
    if weather["humidity"] >= 85:
        tips.append("humid")
    return tips
