import json
import urllib.error
import urllib.parse
import urllib.request


# WMO weather codes mapped to plain English descriptions
WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Thunderstorm with heavy hail"
}


def _fetch_json(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "Nexus-AI/1.1"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _get_location_for_city(city):
    encoded = urllib.parse.quote(city)
    url = f"https://geocoding-api.open-meteo.com/v1/search?name={encoded}&count=1&format=json"
    data = _fetch_json(url)
    results = data.get("results") or []
    if not results:
        return None
    top = results[0]
    label = ", ".join(p for p in (top.get("name"), top.get("country")) if p)
    return top["latitude"], top["longitude"], label


def _get_current_location():
    # Detect approximate city & coordinates from IP when no city is specified
    data = _fetch_json("https://ipwho.is/", timeout=6)
    if data.get("success", True) and "latitude" in data and "longitude" in data:
        label = ", ".join(p for p in (data.get("city"), data.get("country")) if p) or "Your Location"
        return data["latitude"], data["longitude"], label
    return None


def show_weather(city=None):
    """Fetches and prints current weather for a given city or your approximate location."""
    try:
        if city and city.strip():
            location = _get_location_for_city(city.strip())
            if location is None:
                print(f"Nexus: Couldn't find weather location for '{city.strip()}'.")
                return
        else:
            location = _get_current_location()
            if location is None:
                print("Nexus: Couldn't detect your location. Try: weather in <city>")
                return

        lat, lon, label = location
        weather_url = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"
        )
        weather_data = _fetch_json(weather_url)
        current = weather_data["current"]

        code = current.get("weather_code")
        condition = WEATHER_CODES.get(code, f"Weather code {code}")

        print(f"Nexus: Weather for {label}:")
        print(f"  Condition   : {condition}")
        print(f"  Temperature : {current.get('temperature_2m')} °C (feels like {current.get('apparent_temperature')} °C)")
        print(f"  Humidity    : {current.get('relative_humidity_2m')}%")
        print(f"  Wind Speed  : {current.get('wind_speed_10m')} km/h")

    except (urllib.error.URLError, TimeoutError):
        print("Nexus: Could not fetch weather right now (check your internet connection).")
    except Exception as error:
        print(f"Nexus: Couldn't get weather information: {error}")
