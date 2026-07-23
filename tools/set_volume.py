import subprocess

SCHEMA = {
    "type": "function",
    "function": {
        "name": "set_volume",
        "description": "Set the system audio master volume to a percentage.",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {
                    "type": "integer",
                    "description": "Volume level from 0 to 100",
                }
            },
            "required": ["level"],
        },
    },
}


def run(args: dict, TOOLS_CONTEXT=None) -> str:
    level = args.get("level", 50)
    level = max(0, min(100, level))
    try:
        subprocess.run(["amixer", "set", "Master", f"{level}%"], check=True)
        return f"Volume set to {level}%."
    except Exception as e:
        return f"Failed to adjust volume: {e}"
