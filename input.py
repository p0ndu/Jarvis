#!/usr/bin/env/python3
from pathlib import Path
from faster_whisper import WhisperModel
import sounddevice as sd
import tempfile
import numpy as np
import wave


def record_until_enter(SAMPLE_RATE: int) -> Path:
    input("Press Enter to start recording...")
    print("Recording... press Enter to stop.")

    frames = []

    def callback(indata, _frame_count, _time_info, _status):
        frames.append(indata.copy())

    stream = sd.InputStream(
        samplerate=SAMPLE_RATE, channels=1, dtype="int16", callback=callback
    )
    with stream:
        input()

    audio = (
        np.concatenate(frames, axis=0) if frames else np.zeros((0, 1), dtype="int16")
    )

    tmp_path = Path(tempfile.mkstemp(suffix=".wav")[1])
    with wave.open(str(tmp_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(audio.tobytes())

    return tmp_path


# requires an initialised whisper model as global var
def transcribe(wav_path: Path, _whisper_model) -> str:
    # make sure you have a model
    if _whisper_model is None:
        print("Error, no whisper model loaded")
        print(_whisper_model)

    # parse and build the voice input
    parts, _info = _whisper_model.transcribe(str(wav_path))
    text = " ".join(part.text.strip() for part in parts)

    # get rid of old path
    wav_path.unlink(missing_ok=True)

    return text.strip()


if __name__ == "__main__":
    _whisper_model = None
