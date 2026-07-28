#!/usr/bin/env python3

import os
import dotenv
from pathlib import Path
from faster_whisper import WhisperModel

from tools import load_tools


# Constants and setup details
def setup() -> dict:
    dotenv.load_dotenv("conf.env")

    # LLM details
    OLLAMA_URL = "http://localhost:11434/api/chat"
    OLLAMA_MODEL = "llama3-groq-tool-use-8k:latest"

    # STT setup
    # HUGGINGFACE_API_KEY = os.getenv("API_KEY")
    WHISPER_MODEL_SIZE = "small.en"  # tiny.en / base.en / small.en
    SAMPLE_RATE = 16000
    WHISPER_MODEL = WhisperModel(WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")

    # TTS setup
    PIPER_BIN = "piper"  # assumes piper is on PATH
    PIPER_VOICE_PATH = str(
        Path(__file__).parent / "piper_voices" / "en_US-lessac-medium.onnx"
    )

    # System prompt setup
    with open("SOUL.md") as soul:
        text = soul.read()
        SYSTEM_PROMPT = text.strip()

    # Initialise tools
    TOOLS, TOOLS_IMPL = load_tools(os.getenv("TOOLS_DIR"))
    SEARXNG_URL = os.getenv("SEARXNG_URL")

    # build the config
    config = {
        "OLLAMA_URL": OLLAMA_URL,
        "OLLAMA_MODEL": OLLAMA_MODEL,
        "WHISPER_MODEL_SIZE": WHISPER_MODEL_SIZE,
        "WHISPER_MODEL": WHISPER_MODEL,
        "SAMPLE_RATE": SAMPLE_RATE,
        "SYSTEM_PROMPT": SYSTEM_PROMPT,
        "TOOLS": TOOLS,
        "TOOLS_IMPL": TOOLS_IMPL,
        "TOOLS_CONTEXT": {
            # "HUGGINGFACE_API_KEY": HUGGINGFACE_API_KEY,
            "SEARXNG_URL": SEARXNG_URL,
            "PIPER_BIN": PIPER_BIN,
            "PIPER_VOICE_PATH": PIPER_VOICE_PATH,
        },
    }

    return config


if __name__ == "__main__":
    print("inside of new file")
