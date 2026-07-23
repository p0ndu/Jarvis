import subprocess

SCHEMA = {
    "type": "function",
    "function": {
        "name": "open_app",
        "description": "Launch an application by its command name (e.g. 'firefox', 'kitty').",
        "parameters": {
            "type": "object",
            "properties": {
                "app_name": {
                    "type": "string",
                    "description": "Executable name to launch",
                }
            },
            "required": ["app_name"],
        },
    },
}


def run(args: dict, TOOLS_CONTEXT=None) -> str:
    app = args.get("app_name", "")
    if not app.isascii() or any(c in app for c in ";|&$`\n"):
        return f"Refused: '{app}' looks unsafe to launch."
    try:
        subprocess.Popen([app], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return f"Launched {app}."
    except FileNotFoundError:
        return f"Couldn't find an executable called '{app}'."
