import requests

SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Get current weather conditions for a given city or location.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "City name (e.g., 'London', 'New York'). Defaults to 'auto' for local IP location.",
                }
            },
        },
    },
}


def run(args: dict, TOOLS_CONTEXT=None) -> str:
    location = args.get("location", "auto")
    try:
        # Format string '?format=3' returns concise output like "London: ⛅️ +15°C"
        url = f"https://wttr.in/{location}?format=3"
        res = requests.get(url, timeout=5)
        return (
            res.text.strip() if res.status_code == 200 else "Could not fetch weather."
        )
    except Exception as e:
        return f"Weather lookup failed: {e}"
