"""
weather-server/server.py
=========================
MCP server for weather data using Open-Meteo API (free, no API key needed)
and optional OpenWeatherMap (set OPENWEATHER_API_KEY).
"""

import asyncio
import json
import httpx

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent
except ImportError:
    print("MCP not installed. Run: pip install mcp")
    exit(1)

app = Server("weather-server")


async def geocode_city(city: str) -> dict:
    """Get lat/lon for a city using Open-Meteo geocoding API."""
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1, "language": "en"},
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if not results:
            raise ValueError(f"City not found: {city}")
        r = results[0]
        return {"lat": r["latitude"], "lon": r["longitude"], "name": r["name"], "country": r.get("country", "")}


async def get_current_weather(lat: float, lon: float) -> dict:
    """Get current weather from Open-Meteo API (no API key required)."""
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,weather_code",
                "temperature_unit": "celsius",
                "wind_speed_unit": "kmh",
            },
        )
        resp.raise_for_status()
        data = resp.json()
        current = data["current"]
        
        # WMO Weather Code descriptions
        WMO_CODES = {
            0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
            45: "Fog", 48: "Icy fog", 51: "Light drizzle", 61: "Light rain",
            63: "Moderate rain", 65: "Heavy rain", 71: "Light snow", 73: "Moderate snow",
            80: "Rain showers", 95: "Thunderstorm",
        }
        code = current.get("weather_code", 0)
        description = WMO_CODES.get(code, f"Code {code}")

        return {
            "temperature_c": current["temperature_2m"],
            "feels_like_c": current["apparent_temperature"],
            "humidity_pct": current["relative_humidity_2m"],
            "wind_kmh": current["wind_speed_10m"],
            "conditions": description,
        }


async def get_forecast(lat: float, lon: float, days: int = 3) -> list:
    """Get daily weather forecast."""
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
                "forecast_days": min(days, 7),
                "temperature_unit": "celsius",
            },
        )
        resp.raise_for_status()
        data = resp.json()
        daily = data["daily"]
        forecast = []
        for i in range(len(daily["time"])):
            forecast.append({
                "date": daily["time"][i],
                "max_temp_c": daily["temperature_2m_max"][i],
                "min_temp_c": daily["temperature_2m_min"][i],
                "precipitation_mm": daily["precipitation_sum"][i],
            })
        return forecast


@app.list_tools()
async def list_tools():
    return [
        Tool(
            name="get_weather",
            description="Get current weather for any city. Returns temperature, humidity, wind speed, and conditions.",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City name, e.g. 'Delhi', 'London', 'New York'"},
                },
                "required": ["city"],
            },
        ),
        Tool(
            name="get_forecast",
            description="Get multi-day weather forecast for a city.",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {"type": "string"},
                    "days": {"type": "integer", "default": 3, "minimum": 1, "maximum": 7},
                },
                "required": ["city"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    try:
        city = arguments["city"]
        geo = await geocode_city(city)

        if name == "get_weather":
            weather = await get_current_weather(geo["lat"], geo["lon"])
            result = {
                "city": f"{geo['name']}, {geo['country']}",
                "coordinates": {"lat": geo["lat"], "lon": geo["lon"]},
                **weather,
            }
            # Human-readable summary
            summary = (
                f"🌍 {result['city']}\n"
                f"🌡️  Temperature: {result['temperature_c']}°C (feels like {result['feels_like_c']}°C)\n"
                f"💧 Humidity: {result['humidity_pct']}%\n"
                f"💨 Wind: {result['wind_kmh']} km/h\n"
                f"☁️  Conditions: {result['conditions']}"
            )
            return [TextContent(type="text", text=summary)]

        elif name == "get_forecast":
            days = arguments.get("days", 3)
            forecast = await get_forecast(geo["lat"], geo["lon"], days)
            lines = [f"📅 {days}-day forecast for {geo['name']}, {geo['country']}:\n"]
            for day in forecast:
                lines.append(
                    f"  {day['date']}: {day['min_temp_c']}°C – {day['max_temp_c']}°C, "
                    f"Precip: {day['precipitation_mm']}mm"
                )
            return [TextContent(type="text", text="\n".join(lines))]

        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]

    except ValueError as e:
        return [TextContent(type="text", text=f"Error: {e}")]
    except httpx.HTTPError as e:
        return [TextContent(type="text", text=f"API error: {e}")]
    except Exception as e:
        return [TextContent(type="text", text=f"Unexpected error: {e}")]


if __name__ == "__main__":
    print("Weather MCP Server starting (Open-Meteo, no API key required)")
    asyncio.run(stdio_server(app))
