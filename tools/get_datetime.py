from datetime import datetime

SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_datetime",
        "description": "Get the current date and time.",
        "parameters": {"type": "object", "properties": {}},
    },
}


def run(args: dict, TOOLS_CONTEXT=None) -> str:
    return datetime.now().strftime("%A, %d %B %Y, %H:%M")
