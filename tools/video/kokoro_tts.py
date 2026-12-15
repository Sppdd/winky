"""Kokoro neural TTS (kokoro-onnx), the voice of the demo videos. Run with the Kokoro venv:
    ~/Developer/qMora/kokoro/.venv/bin/python kokoro_tts.py VOICE SPEED OUT.wav "text"
Model files: kokoro-v1.0.onnx and voices-v1.0.bin in $KOKORO (default ~/Developer/qMora/kokoro)."""
import os, sys
import soundfile as sf
from kokoro_onnx import Kokoro

K = os.environ.get("KOKORO", os.path.expanduser("~/Developer/qMora/kokoro"))
voice, speed, out, text = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
samples, rate = Kokoro(f"{K}/kokoro-v1.0.onnx", f"{K}/voices-v1.0.bin").create(text, voice=voice, speed=speed, lang="en-us")
sf.write(out, samples, rate)
