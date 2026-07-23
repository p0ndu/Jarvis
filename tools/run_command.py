import subprocess

SCHEMA = {
    "type": "function",
    "function": {
        "name": "run_command",
        "description": "Run a shell command and return its output. Use only for safe, non-destructive commands.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to run",
                }
            },
            "required": ["command"],
        },
    },
}


def run(args: dict, TOOL_CONTEXT=None) -> str:
    cmd = args.get("command", "")
    # Extremely blunt safety net — expand this allowlist/denylist to taste before
    # trusting this tool with anything you care about.
    denied = ["rm ", "mkfs", "dd ", ":(){", "shutdown", "reboot", "> /dev"]
    if any(bad in cmd for bad in denied):
        return "Refused: command matched a denylist pattern."
    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=15
        )
        output = (result.stdout or result.stderr or "").strip()
        return output[:500] if output else "(no output)"
    except subprocess.TimeoutExpired:
        return "Command timed out."
