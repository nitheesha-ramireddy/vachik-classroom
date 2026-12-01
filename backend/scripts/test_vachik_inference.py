#!/usr/bin/env python3
"""Real Vachik Bhava inference smoke test.

This script attempts REAL inference using the official `vachik` runtime and the
selected model. It never reports mock audio as real Vachik output.

Usage:
  cd backend
  .venv/bin/python scripts/test_vachik_inference.py

Optional env vars:
  VACHIK_MODEL_ID=viswamaicoe/vachik-bhava-indic-82M
  VACHIK_MODEL_ID=./models/vachik-bhava-indic-82M  (if runtime supports local dir)
  VACHIK_VOICE=syspin_te_f
  VACHIK_OUT=./storage/test_audio/vachik_real_test.wav
"""

from __future__ import annotations

import os
import sys
import time
import wave
from pathlib import Path

MODEL_ID = os.getenv("VACHIK_MODEL_ID", "viswamaicoe/vachik-bhava-indic-82M")
VOICE = os.getenv("VACHIK_VOICE", "syspin_te_f")
OUT = Path(os.getenv("VACHIK_OUT", "./storage/test_audio/vachik_real_test.wav"))
TEXT = os.getenv(
    "VACHIK_TEXT",
    "నమస్కారం, ఇది వాచిక్ తరగతి గదిలో నిజమైన తెలుగు వాక్య పరీక్ష.",
)


def fail(msg: str, code: int = 2) -> "None":
    print(f"[FAIL] {msg}")
    sys.exit(code)


def main() -> int:
    print("== Vachik real inference smoke test ==")
    print(f"model_id: {MODEL_ID}")
    print(f"voice: {VOICE}")
    print(f"out: {OUT}")

    try:
        import vachik  # type: ignore
    except Exception as e:
        print("[BLOCKED] Official 'vachik' Python runtime is not installed/importable.")
        print(f"Import error: {e}")
        print(
            "Model card documents: pip install \"vachik[bhava]\" and "
            "vachik.from_pretrained(...). As of investigation, this package was not "
            "publicly available on PyPI. Install the official runtime from "
            "Swecha/VISWAM.AI maintainers, then rerun this script."
        )
        return 3

    from_pretrained = getattr(vachik, "from_pretrained", None)
    if from_pretrained is None:
        fail("Installed vachik package does not expose from_pretrained().")

    t0 = time.time()
    try:
        tts = from_pretrained(MODEL_ID)
    except Exception as e:
        fail(f"Model initialization failed: {e}")
    init_s = time.time() - t0
    print(f"[OK] Model initialized in {init_s:.2f}s")

    sample_rate = int(getattr(tts, "sample_rate", 24000))
    print(f"sample_rate: {sample_rate}")

    t1 = time.time()
    try:
        audio = tts(TEXT, voice=VOICE)
    except Exception as e:
        fail(f"Inference failed: {e}")
    infer_s = time.time() - t1
    print(f"[OK] Inference completed in {infer_s:.2f}s")

    try:
        import numpy as np
    except Exception as e:
        fail(f"numpy required for validation: {e}")

    arr = np.asarray(audio).reshape(-1)
    if arr.size == 0:
        fail("Generated audio is empty.")
    duration = arr.size / float(sample_rate)
    if duration <= 0.2:
        fail(f"Audio duration too short: {duration:.3f}s")
    print(f"[OK] Non-empty audio: {arr.size} samples, {duration:.2f}s")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    # Prefer official save if present
    save_wav = getattr(vachik, "save_wav", None)
    if callable(save_wav):
        save_wav(str(OUT), audio, sample_rate)
    else:
        pcm = (np.clip(arr, -1.0, 1.0) * 32767.0).astype(np.int16)
        with wave.open(str(OUT), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm.tobytes())

    with wave.open(str(OUT), "rb") as wf:
        channels = wf.getnchannels()
        sr = wf.getframerate()
        n = wf.getnframes()
        sampwidth = wf.getsampwidth()
    wav_duration = n / float(sr) if sr else 0
    print(f"[OK] WAV written: {OUT}")
    print(f"channels={channels} sample_rate={sr} sampwidth={sampwidth} frames={n} duration={wav_duration:.2f}s")

    if channels != 1:
        fail(f"Expected mono WAV, got channels={channels}")
    if sr != 24000:
        print(f"[WARN] Expected 24000 Hz for Bhava, got {sr}")
    if wav_duration <= 0.2:
        fail("WAV duration too short")

    print("[SUCCESS] Real Vachik inference verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
