#!/usr/bin/env python3
"""
Textual TUI front-end for Jarvis.

This is just the "main" panel for now — the one that's always on screen:
  - scrolling message window
  - text input box
  - voice input toggle (start/stop, no blocking input() calls)
  - a small loading indicator while the agent is thinking

It reuses run_turn() from main.py as-is, so agent behavior (tool calls,
history, etc.) doesn't change — this is purely a new front-end sitting
on top of the existing pipeline. No async refactor of the pipeline was
needed: Textual's @work(thread=True) workers run the blocking
requests.post() calls in a background thread so the UI never freezes.

Other panels (tool activity, logs, whatever else) can be added later as
additional widgets that toggle visibility — this file only builds the
part that's always present.
"""

import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, Footer, Header, Input, LoadingIndicator, RichLog

from main import run_turn
from setup import setup


class Recorder:
    """Start/stop mic capture on demand.

    input.record_until_enter() blocks on input() twice, which assumes it
    owns stdin the way a plain terminal loop does. Under Textual, stdin is
    owned by the app's own key handling, so recording here is just an
    explicit start()/stop() pair instead — triggered by a button press or
    keybinding rather than by pressing Enter.
    """

    def __init__(self, sample_rate: int):
        self.sample_rate = sample_rate
        self._frames = []
        self._stream = None

    @property
    def recording(self) -> bool:
        return self._stream is not None

    def start(self) -> None:
        self._frames = []

        def callback(indata, _frame_count, _time_info, _status):
            self._frames.append(indata.copy())

        self._stream = sd.InputStream(
            samplerate=self.sample_rate, channels=1, dtype="int16", callback=callback
        )
        self._stream.start()

    def stop(self) -> Path:
        self._stream.stop()
        self._stream.close()
        self._stream = None

        audio = (
            np.concatenate(self._frames, axis=0)
            if self._frames
            else np.zeros((0, 1), dtype="int16")
        )
        tmp_path = Path(tempfile.mkstemp(suffix=".wav")[1])
        with wave.open(str(tmp_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(audio.tobytes())
        return tmp_path


def speak(text: str, piper_voice: str, piper_bin: str) -> None:
    """Simplified TTS playback for the TUI.

    main.py's speak() polls stdin with select() so an Enter press can cut
    off playback. That's not safe to reuse here since Textual owns
    stdin/stdout for its own input handling — two things selecting on fd 0
    at once is a good way to get flaky behavior. This version just plays
    synchronously and drops the interrupt-on-Enter feature. If you want
    interrupt-to-stop-talking back, it should be wired to a Textual
    keybinding that terminates the Popen, not a raw stdin poll.
    """
    if not text or not Path(piper_voice).exists():
        return

    wav_path = Path(tempfile.mkstemp(suffix=".wav")[1])
    try:
        piper = subprocess.run(
            [piper_bin, "--model", piper_voice, "--output_file", str(wav_path)],
            input=text,
            text=True,
            capture_output=True,
        )
        if piper.returncode != 0:
            return
        subprocess.run(
            ["paplay", str(wav_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        wav_path.unlink(missing_ok=True)


class JarvisApp(App):
    CSS = """
    Screen {
        layout: vertical;
    }

    #chat-log {
        height: 1fr;
        border: round $accent;
        margin: 1 1 0 1;
    }

    #loading {
        height: 1;
        margin: 0 1;
    }

    #input-row {
        height: 3;
        margin: 0 1 1 1;
    }

    #chat-input {
        width: 1fr;
    }

    #voice-btn {
        width: auto;
        min-width: 12;
    }
    """

    BINDINGS = [
        ("ctrl+r", "toggle_voice", "Record"),
        ("ctrl+q", "quit", "Quit"),
    ]

    def __init__(self, config: dict):
        super().__init__()
        self.cfg = config
        self.history = [{"role": "system", "content": config["SYSTEM_PROMPT"]}]
        self.recorder = Recorder(config["SAMPLE_RATE"])
        self._busy = False

    def compose(self) -> ComposeResult:
        yield Header()
        yield RichLog(id="chat-log", wrap=True, markup=True)
        yield LoadingIndicator(id="loading")
        with Horizontal(id="input-row"):
            yield Input(placeholder="Type a message...", id="chat-input")
            yield Button("Record", id="voice-btn")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#loading", LoadingIndicator).display = False
        self.query_one("#chat-input", Input).focus()
        self.log_line("Jarvis is ready. Ctrl+R to talk, or just type.", "dim")

    # ---------- small helpers ----------

    def log_line(self, text: str, style: str | None = None) -> None:
        log = self.query_one("#chat-log", RichLog)
        log.write(f"[{style}]{text}[/{style}]" if style else text)

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.query_one("#loading", LoadingIndicator).display = busy
        self.query_one("#chat-input", Input).disabled = busy
        self.query_one("#voice-btn", Button).disabled = busy

    # ---------- text input ----------

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text or self._busy:
            return
        event.input.value = ""
        self.submit_user_text(text)

    # ---------- voice input ----------

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "voice-btn":
            self.action_toggle_voice()

    def action_toggle_voice(self) -> None:
        if self._busy:
            return
        btn = self.query_one("#voice-btn", Button)
        if not self.recorder.recording:
            self.recorder.start()
            btn.label = "Stop"
            self.log_line("Listening...", "dim")
        else:
            btn.label = "Record"
            wav_path = self.recorder.stop()
            self.set_busy(True)
            self.transcribe_and_submit(wav_path)

    @work(thread=True)
    def transcribe_and_submit(self, wav_path: Path) -> None:
        from input import transcribe

        text = transcribe(wav_path, self.cfg["WHISPER_MODEL"])
        if not text:
            self.call_from_thread(self.log_line, "(heard nothing, try again)", "dim")
            self.call_from_thread(self.set_busy, False)
            return
        self.call_from_thread(self.submit_user_text, text)

    # ---------- shared turn logic (text and voice both end up here) ----------

    def submit_user_text(self, text: str) -> None:
        self.log_line(f"[b]You:[/b] {text}")
        self.set_busy(True)
        self.run_agent_turn(text)

    @work(thread=True)
    def run_agent_turn(self, text: str) -> None:
        reply = run_turn(
            text,
            self.history,
            self.cfg["OLLAMA_URL"],
            self.cfg["OLLAMA_MODEL"],
            self.cfg["TOOLS"],
            self.cfg["TOOLS_IMPL"],
            self.cfg["TOOLS_CONTEXT"],
        )
        self.call_from_thread(self.log_line, f"[b]Jarvis:[/b] {reply}")
        self.call_from_thread(self.set_busy, False)
        speak(
            reply,
            self.cfg["TOOLS_CONTEXT"]["PIPER_VOICE_PATH"],
            self.cfg["TOOLS_CONTEXT"]["PIPER_BIN"],
        )


def main() -> None:
    config = setup()
    print(config)
    JarvisApp(config).run()


if __name__ == "__main__":
    main()
