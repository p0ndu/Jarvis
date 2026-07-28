#!/usr/bin/env python3
"""
Minimal local voice assistant: push-to-talk -> whisper -> Ollama (tool calling) -> Piper TTS

Flow per turn:
  1. Press Enter to start recording, press Enter again to stop.
  2. faster-whisper transcribes the audio locally.
  3. Transcript + tool schema sent to a local Ollama model.
  4. If the model requests a tool call, we execute it locally and feed the result back.
  5. Final text response is spoken aloud via Piper.

This is intentionally minimal so you can see every step of the loop and extend it
(swap push-to-talk for a wake word, add more tools, add streaming, etc).
"""

import json
import subprocess
import sys
import tempfile
import select
import requests
from pathlib import Path

import input
from setup import setup

# ---------------------------------------------------------------------------
# LLM call with tool-calling loop
# ---------------------------------------------------------------------------


def trim_history(history, max_messages=10):
    system = history[0]
    recent = history[-max_messages:]
    return [system] + recent


def ask_ollama(messages: list, OLLAMA_URL, OLLAMA_MODEL, TOOLS) -> dict:
    payload = {
        "model": OLLAMA_MODEL,
        "messages": messages,
        "tools": TOOLS,
        "stream": False,
        "options": {"temperature": 0.1},
    }

    # log the payload
    print(json.dumps(payload))
    print(f"Tool count: {len(['tools'])}")

    resp = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=120,
    )

    if not resp.ok:
        print("OLLAMA ERROR BODY")
        print(resp.text)

    resp.raise_for_status()

    return resp.json()["message"]


def run_turn(
    user_text: str,
    history: list,
    OLLAMA_URL,
    OLLAMA_MODEL,
    TOOLS,
    TOOLS_IMPL,
    TOOLS_CONTEXT,
) -> str:
    history.append({"role": "user", "content": user_text})

    for _ in range(5):  # cap tool-call loops so a confused model can't spin forever
        message = ask_ollama(history, OLLAMA_URL, OLLAMA_MODEL, TOOLS)
        history.append(message)

        tool_calls = message.get("tool_calls")
        if not tool_calls:
            return message.get("content", "")

        for call in tool_calls:
            name = call["function"]["name"]
            args = call["function"].get("arguments", {})
            if isinstance(args, str):
                args = json.loads(args or "{}")

            impl = TOOLS_IMPL.get(name)
            result = impl(args, TOOLS_CONTEXT) if impl else f"Unknown tool: {name}"
            print(f"  [tool] {name}({args}) -> {result}")

            history.append({"role": "tool", "content": str(result), "name": name})

    return "Hit the tool-call limit for this turn — something looped."


# ---------------------------------------------------------------------------
# Text-to-speech
# ---------------------------------------------------------------------------


def speak(text: str, PIPER_VOICE, PIPER_BIN) -> None:
    if not text:
        return
    print(f"Jarvis: {text}")

    if not Path(PIPER_VOICE).exists():
        print("  (Piper voice not found — skipping TTS. See README for setup.)")
        return

    # Build the output audio
    wav_path = Path(tempfile.mkstemp(suffix=".wav")[1])
    piper = subprocess.run(
        [PIPER_BIN, "--model", PIPER_VOICE, "--output_file", str(wav_path)],
        input=text,
        text=True,
        capture_output=True,
    )
    if piper.returncode != 0:
        print("  Piper error:", piper.stderr.strip())
        return

    # Speak it using paplay
    playback = subprocess.Popen(
        ["paplay", str(wav_path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # stop speaking if the user presses enter
    try:
        while playback.poll() is None:
            ready, _, _ = select.select([sys.stdin], [], [], 0.1)

            if ready:
                # if the user presses enter, it sits in the input buffer
                # when this happens it should stop talking
                # deliberately DO NOT CONSUME THE NEWLINE
                # this is so that later on the rest of the code sees it and triggers STT
                playback.terminate()
                playback.wait()
                break

    finally:
        wav_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------


def main():
    config = setup()
    history = [{"role": "system", "content": config["SYSTEM_PROMPT"]}]
    _whisper_model = config["WHISPER_MODEL"]

    TOOLS = config["TOOLS"]
    TOOLS_IMPL = config["TOOLS_IMPL"]
    TOOLS_CONTEXT = config["TOOLS_CONTEXT"]

    print("Local Jarvis. Ctrl+C to quit.\n")

    while True:
        try:
            # Get voice input
            wav_path = input.record_until_enter(config["SAMPLE_RATE"])
            user_text = input.transcribe(wav_path, _whisper_model)

            if not user_text:
                print("(heard nothing, try again)")
                continue

            print(f"You: {user_text}")

            # trim history
            history = trim_history(history)

            # Call agent
            reply = run_turn(
                user_text,
                history,
                config["OLLAMA_URL"],
                config["OLLAMA_MODEL"],
                TOOLS,
                TOOLS_IMPL,
                TOOLS_CONTEXT,
            )
            speak(reply, TOOLS_CONTEXT["PIPER_VOICE_PATH"], TOOLS_CONTEXT["PIPER_BIN"])
            print()

        except KeyboardInterrupt:
            print("\nBye.")
            sys.exit(0)


if __name__ == "__main__":
    main()
