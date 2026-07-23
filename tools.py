#!/usr/bin/env python3

import sys
import importlib
from pathlib import Path


# --------------------------------------------
# tooling logic for the agent
# each tool needs a json schema entry (direclty below), and a matching function in TOOL_IMPL (bottom of the file)
# --------------------------------------------
def load_tools(tools_dir: str | Path):
    """
    Scans tools_dir for .py files, each expected to define:
      - SCHEMA: dict   (OpenAI-style function schema)
      - run(args: dict) -> str

    Returns (TOOLS, TOOL_IMPL):
      TOOLS      -> list of schema dicts, ready to pass to the model
      TOOL_IMPL  -> {tool_name: callable} dispatch map
    """
    tools_dir = Path(tools_dir)
    TOOLS = []
    TOOL_IMPL = {}

    # need to dynamically import the different .py files
    # get all tool files
    for file in sorted(tools_dir.glob("*.py")):
        # skip __init__.py, _helpers.py, etc.
        if file.stem.startswith("_"):
            continue

        # build the module from the file
        module_name = f"Tools.{file.stem}"
        spec = importlib.util.spec_from_file_location(module_name, file)
        module = importlib.util.module_from_spec(spec)

        # try to add the module
        try:
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
        except Exception as e:
            print(f"[tool_loader] Failed to load {file.name}: {e}")
            continue

        # if it is missing something
        if not hasattr(module, "SCHEMA") or not hasattr(module, "run"):
            print(f"[tool_loader] Skipping {file.name}: missing SCHEMA or run()")
            continue

        # check everything looks okay
        name = module.SCHEMA["function"]["name"]
        if name != file.stem:
            print(
                f"[tool_loader] Warning: {file.name} defines tool "
                f"'{name}', filename mismatch (cosmetic only)"
            )

        # avoid duplicating tools
        if name in TOOL_IMPL:
            print(f"[tool_loader] Warning: duplicate tool name '{name}', overwriting")

        # build and output
        TOOLS.append(module.SCHEMA)
        TOOL_IMPL[name] = module.run

    return TOOLS, TOOL_IMPL

    # TOOLS = [
    #     {
    #         "type": "function",
    #         "function": {
    #             "name": "get_datetime",
    #             "description": "Get the current date and time.",
    #             "parameters": {"type": "object", "properties": {}},
    #         },
    #     },
    #     {
    #         "type": "function",
    #         "function": {
    #             "name": "open_app",
    #             "description": "Launch an application by its command name (e.g. 'firefox', 'kitty').",
    #             "parameters": {
    #                 "type": "object",
    #                 "properties": {
    #                     "app_name": {
    #                         "type": "string",
    #                         "description": "Executable name to launch",
    #                     }
    #                 },
    #                 "required": ["app_name"],
    #             },
    #         },
    #     },
    #     {
    #         "type": "function",
    #         "function": {
    #             "name": "run_command",
    #             "description": "Run a shell command and return its output. Use only for safe, non-destructive commands.",
    #             "parameters": {
    #                 "type": "object",
    #                 "properties": {
    #                     "command": {
    #                         "type": "string",
    #                         "description": "The shell command to run",
    #                     }
    #                 },
    #                 "required": ["command"],
    #             },
    #         },
    #     },
    #     {
    #         "type": "function",
    #         "function": {
    #             "name": "set_volume",
    #             "description": "Set the system audio master volume to a percentage.",
    #             "parameters": {
    #                 "type": "object",
    #                 "properties": {
    #                     "level": {
    #                         "type": "integer",
    #                         "description": "Volume level from 0 to 100",
    #                     }
    #                 },
    #                 "required": ["level"],
    #             },
    #         },
    #     },
    #     {
    #         "type": "function",
    #         "function": {
    #             "name": "get_weather",
    #             "description": "Get current weather conditions for a given city or location.",
    #             "parameters": {
    #                 "type": "object",
    #                 "properties": {
    #                     "location": {
    #                         "type": "string",
    #                         "description": "City name (e.g., 'London', 'New York'). Defaults to 'auto' for local IP location.",
    #                     }
    #                 },
    #             },
    #         },
    #     },
    #     {
    #         "type": "function",
    #         "function": {
    #             "name": "web_search",
    #             "description": "Look up quick factual information or recent news on the internet.",
    #             "parameters": {
    #                 "type": "object",
    #                 "properties": {
    #                     "query": {
    #                         "type": "string",
    #                         "description": "The search term or question to look up",
    #                     }
    #                 },
    #                 "required": ["query"],
    #             },
    #         },
    #     },
    # ]
    #
    # # ---------------------------------------
    # # concrete tool implementations
    # # ---------------------------------------
    #
    #
    # def tool_set_volume(args: dict) -> str:
    #     level = args.get("level", 50)
    #     # Clamp between 0 and 100
    #     level = max(0, min(100, level))
    #
    #     # Example for Linux / ALSA (for Windows, swap with ncmd / sounddevice / PowerShell)
    #     try:
    #         subprocess.run(["amixer", "set", "Master", f"{level}%"], check=True)
    #         return f"Volume set to {level}%."
    #     except Exception as e:
    #         return f"Failed to adjust volume: {e}"
    #
    #
    # def tool_get_weather(args: dict) -> str:
    #     location = args.get("location", "auto")
    #     try:
    #         # Format string '?format=3' returns concise output like "London: ⛅️ +15°C"
    #         url = f"https://wttr.in/{location}?format=3"
    #         res = requests.get(url, timeout=5)
    #         return (
    #             res.text.strip() if res.status_code == 200 else "Could not fetch weather."
    #         )
    #     except Exception as e:
    #         return f"Weather lookup failed: {e}"
    #
    #
    # def tool_web_search(args: dict) -> str:
    #     query = args.get("query", "")
    #     try:
    #         # duckduckgo because it doesnt need auth
    #         url = "https://api.duckduckgo.com/"
    #         params = {"q": query, "format": "json", "no_redirect": 1, "no_html": 1}
    #         res = requests.get(url, params=params, timeout=5).json()
    #
    #         answer = res.get("AbstractText") or res.get("Answer")
    #         if answer:
    #             return answer[:400]
    #
    #         # Fall back to related topics if abstract is empty
    #         topics = [t["Text"] for t in res.get("RelatedTopics", []) if "Text" in t]
    #         return topics[0] if topics else "No direct answer found."
    #     except Exception as e:
    #         return f"Search failed: {e}"
    #
    #
    # def tool_get_datetime(_args: dict) -> str:
    #     return datetime.now().strftime("%A, %d %B %Y, %H:%M")
    #
    #
    # def tool_open_app(args: dict) -> str:
    #     app = args.get("app_name", "")
    #     if not app.isascii() or any(c in app for c in ";|&$`\n"):
    #         return f"Refused: '{app}' looks unsafe to launch."
    #     try:
    #         subprocess.Popen([app], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    #         return f"Launched {app}."
    #     except FileNotFoundError:
    #         return f"Couldn't find an executable called '{app}'."
    #
    #
    # def tool_run_command(args: dict) -> str:
    #     cmd = args.get("command", "")
    #     # Extremely blunt safety net — expand this allowlist/denylist to taste before
    #     # trusting this tool with anything you care about.
    #     denied = ["rm ", "mkfs", "dd ", ":(){", "shutdown", "reboot", "> /dev"]
    #     if any(bad in cmd for bad in denied):
    #         return "Refused: command matched a denylist pattern."
    #     try:
    #         result = subprocess.run(
    #             cmd, shell=True, capture_output=True, text=True, timeout=15
    #         )
    #         output = (result.stdout or result.stderr or "").strip()
    #         return output[:500] if output else "(no output)"
    #     except subprocess.TimeoutExpired:
    #         return "Command timed out."
    #
    #
    # # function map
    # TOOL_IMPL = {
    #     # access functions
    #     "get_datetime": tool_get_datetime,
    #     "get_weather": tool_get_weather,
    #     # execute functions
    #     "open_app": tool_open_app,
    #     "run_command": tool_run_command,
    #     "web_search": tool_web_search,
    #     # modification functions
    #     "set_volume": tool_set_volume,
    # }
