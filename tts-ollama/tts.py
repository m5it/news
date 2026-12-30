#!/usr/bin/env python3
"""
tts.py — Turn text into speech using an Ollama TTS model (e.g. lfm3-audio, phonon).

Uses Ollama's SPEECH endpoint (OpenAI-compatible /v1/audio/speech).
ZERO dependencies — standard library only. No pip install.

Usage:
    python tts.py "hola mundo"                 # save to hola_mundo.wav
    python tts.py "hola" -o hola.wav           # save to a file
    python tts.py "hola" --play                # PLAY directly (no file)
    python tts.py "hola" --play --voice female-american-english
    python tts.py "hola" --play -o hola.wav    # play AND save
    python tts.py "hola" --model phonon --voice Zoey
    python tts.py "hola" --host 192.168.1.50 --port 11434
"""

import argparse
import json
import os
import shutil
import subprocess
import struct
import sys
import tempfile
import urllib.request
import urllib.error


def fix_wav_header(data: bytes) -> bytes:
    """Streamed WAVs have 'max value' size fields. Fix them so players work."""
    if len(data) < 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return data
    buf = bytearray(data)
    off = 12
    while off + 8 <= len(buf):
        if buf[off:off + 4] == b"data":
            actual = len(buf) - (off + 8)
            if actual > 0:
                struct.pack_into("<I", buf, off + 4, actual)   # data chunk size
                struct.pack_into("<I", buf, 4, len(buf) - 8)   # RIFF size
            break
        size = struct.unpack_from("<I", buf, off + 4)[0]
        off = off + 8 + size
        if off % 2 == 1:
            off += 1
    return bytes(buf)


def speak(text, model, host, port, voice):
    """Call Ollama /v1/audio/speech. Returns raw response bytes."""
    url = f"http://{host}:{port}/v1/audio/speech"
    payload = {
        "model": model,
        "input": text,
        "voice": voice,
        "response_format": "wav",
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", "replace")
        print(f"HTTP {e.code}: {err}", file=sys.stderr)
        if "voice" in err.lower():
            print("\nAvailable voices (try one):", file=sys.stderr)
            print(err, file=sys.stderr)
        raise SystemExit(1)
    except Exception as e:
        print(f"Request failed: {e}", file=sys.stderr)
        raise SystemExit(1)


def find_player():
    """Return the first installed audio player (Ollama's preferred order)."""
    for p in ("paplay", "pw-play", "aplay", "ffplay", "play"):
        if shutil.which(p):
            return p
    return None


def play_wav(wav_bytes):
    """Play WAV bytes using the first available player. Returns the player name used."""
    player = find_player()
    if not player:
        raise SystemExit(
            "ERROR: no audio player found. Try installing one:\n"
            "  sudo apt install sox        (play)\n"
            "  sudo apt install ffmpeg      (ffplay)\n"
            "  sudo apt install pulseaudio-alsa-utils  (aplay)\n"
        )
    fd, tmp = tempfile.mkstemp(suffix=".wav", prefix="tts_")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(wav_bytes)
        if player == "ffplay":
            cmd = [player, "-nodisp", "-autoexit", "-loglevel", "error", tmp]
        else:
            cmd = [player, tmp]
        print(f"Playing with {player!r} ...", file=sys.stderr)
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(f"Player {player!r} failed with exit code {e.returncode}", file=sys.stderr)
        raise SystemExit(1)
    finally:
        os.unlink(tmp)
    return player


def _safe_name(text, maxlen=40):
    safe = "".join(c if (c.isalnum() or c in " -") else "_" for c in text).strip()
    return (safe.replace(" ", "_")[:maxlen]) or "speech"


def main():
    p = argparse.ArgumentParser(
        description="Text-to-speech via Ollama (stdlib only).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='Examples:\n'
                '  python tts.py "hola mundo"\n'
                '  python tts.py "hola" --play\n'
                '  python tts.py "hola" --play --voice female-american-english\n'
                '  python tts.py "hola" --play -o hola.wav\n'
                '  python tts.py "hola" --model phonon --voice Zoey\n'
                '  python tts.py "hola" --host 192.168.1.50 --port 11434\n',
    )
    p.add_argument("text", help="Text to convert to speech")
    p.add_argument("-o", "--output", default=None, help="Output .wav file (default: <text>.wav when saving)")
    p.add_argument("--play", action="store_true", help="Play the audio directly (no file saved unless -o given)")
    p.add_argument("--model", default="lfm3-audio", help="TTS model (default: lfm3-audio)")
    p.add_argument("--voice", default="default", help="Voice (default: default; list: ollama show <model>)")
    p.add_argument("--host", default="localhost", help="Ollama host (default: localhost)")
    p.add_argument("--port", type=int, default=11434, help="Ollama port (default: 11434)")
    args = p.parse_args()

    print(f"Speaking '{args.text[:60]}' via {args.model} (voice={args.voice}) ...", file=sys.stderr)
    raw = speak(args.text, args.model, args.host, args.port, args.voice)

    if raw[:4] != b"RIFF":
        print(f"\nERROR: response is not WAV (first bytes: {raw[:16].hex()})", file=sys.stderr)
        raise SystemExit(1)

    wav = fix_wav_header(raw)

    if args.play:
        player = play_wav(wav)
        if args.output is None:
            print(f"Done ({player}). No file saved (use -o to save too).")
        else:
            with open(args.output, "wb") as f:
                f.write(wav)
            print(f"Done ({player}); also saved to {args.output}.")
    else:
        out = args.output if args.output is not None else f"{_safe_name(args.text)}.wav"
        with open(out, "wb") as f:
            f.write(wav)
        data_off = wav.find(b"data")
        data_len = struct.unpack_from("<I", wav, data_off + 4)[0] if data_off >= 0 else 0
        print(f"OK: saved {len(wav)} bytes -> {out}")
        print(f"    speech data: {data_len} bytes (~{data_len/24000:.1f}s @24kHz)")
        print(f"    Play it:  play {out!r}     (or: aplay {out!r}  or: ffplay {out!r})")


if __name__ == "__main__":
    main()
