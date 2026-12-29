"""
main.py — CLI entry point for the Video Summarizer.

Usage (Spanish example):
    python main.py video.mp4 --language es
    python main.py video.mp4 --language es --split --segment-seconds 600
    python main.py video.mp4 --language es --output resumen.txt --save-transcript

Usage (English example):
    python main.py video.mp4 --language en
"""

import argparse
import sys
import os
import time

from transcribe import transcribe_single, transcribe_split, merge_chunks
from summarize import summarize, summarize_with_splitting


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Summarize a video: extract audio → transcribe → summarize.",
        epilog="""
Examples (Spanish / Español):
  python main.py video.mp4 --language es
  python main.py video.mp4 --language es --split --segment-seconds 600
  python main.py video.mp4 --language es --output resumen.txt --save-transcript

Examples (English):
  python main.py video.mp4 --language en
  python main.py video.mp4 --language es --transcript-only
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("video", help="Path to the video file (mp4, mkv, webm, etc.)")
    parser.add_argument("--model", default="medium",
        help="Whisper model: tiny|base|small|medium|large-v2 (default: medium)")
    parser.add_argument("--language", default=None,
        help="ISO-639-1 language code: es (Spanish), en (English), "
             "fr, de, it, pt, ja, ko, zh, ru, ar, etc. "
             "Default: auto-detect")
    parser.add_argument("--backend", default="ollama",
        help="LLM backend: ollama|openai (default: ollama)")
    parser.add_argument("--llm-model", default="llama3.1:8b",
        help="LLM model name (default: llama3.1:8b for ollama, "
             "gpt-4o-mini for openai)")
    parser.add_argument("--max-tokens", type=int, default=500,
        help="Max tokens for each summary segment (default: 500)")
    parser.add_argument("--temperature", type=float, default=0.3,
        help="Sampling temperature (default: 0.3)")
    parser.add_argument("--device", default="cuda",
        help="Whisper device: cuda|cpu (default: cuda)")
    parser.add_argument("--output", default=None,
        help="Save summary to this file (in addition to stdout)")
    parser.add_argument("--save-transcript", action="store_true",
        help="Also save the full transcript to <video>.transcript.txt")
    parser.add_argument("--transcript-only", action="store_true",
        help="Skip summarization — only extract and output the transcript "
             "(useful for raw speech-to-text)")

    # --- Split mode (for long videos) ---
    parser.add_argument("--split", action="store_true",
        help="Split video into segments before transcription "
             "(useful for very long videos). Requires --segment-seconds.")
    parser.add_argument("--segment-seconds", type=int, default=600,
        help="Seconds per segment when --split is used (default: 600 = 10 min)")

    args = parser.parse_args()

    if args.split and not (60 <= args.segment_seconds <= 1800):
        print("Error: --segment-seconds must be between 60 and 1800.", file=sys.stderr)
        return 1

    if not os.path.isfile(args.video):
        print(f"Error: file not found: {args.video}", file=sys.stderr)
        return 1

    # --- 1. Transcribe ---------------------------------------------
    if args.split:
        seg_label = f"({args.segment_seconds // 60} min × {args.segment_seconds % 60 // 60}s segments)"
        print(f"▶  SPLIT MODE: {args.video}")
        print(f"   Whisper model: {args.model}  |  device: {args.device}")
        print(f"   Splitting into {args.segment_seconds}s segments…")
    else:
        print(f"▶  Extracting audio from: {args.video}")
        print(f"   Whisper model: {args.model}  |  device: {args.device}")

    lang_label = args.language or "auto-detect"
    print(f"   Language: {lang_label}")

    t0 = time.time()
    try:
        if args.split:
            chunks = transcribe_split(
                args.video,
                model_name=args.model,
                language=args.language,
                device=args.device,
                segment_seconds=args.segment_seconds,
            )
            print(f"   ✓ Split into {len(chunks)} segments, transcribed all")
            for c in chunks:
                print(f"     {c.label}: {len(c.text)} chars")
            result = merge_chunks(chunks)
        else:
            result = transcribe_single(
                args.video,
                model_name=args.model,
                language=args.language,
                device=args.device,
            )

    except Exception as e:
        print(f"✗ Transcription failed: {e}", file=sys.stderr)
        return 1

    t_transcribe = time.time() - t0
    print(f"   ✓ Transcribed in {t_transcribe:.1f}s")
    print(f"   Duration: {result.duration_seconds:.0f}s  |  "
          f"Characters: {len(result.text)}")

    if args.save_transcript:
        out_path = os.path.splitext(args.video)[0] + ".transcript.txt"
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(result.text)
        print(f"   ✓ Transcript saved to: {out_path}")
    # --- Early exit: transcript only --------------------------------
    if args.transcript_only:
        print("\n" + "=" * 60)
        print("TRANSCRIPT")
        print("=" * 60)
        print(result.text)
        print("=" * 60)
        print(f"\nTotal time: {t_transcribe:.1f}s")

        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(result.text + "\n")
            print(f"✓ Transcript saved to: {args.output}")

        return 0
    print(f"\n▶  Summarizing with backend='{args.backend}' "
          f"model='{args.llm_model}'")

    t1 = time.time()
    try:
        summary = summarize_with_splitting(
            transcript=result.text,
            backend=args.backend,
            model=args.llm_model,
            max_tokens=args.max_tokens,
            temperature=args.temperature,
        )
    except Exception as e:
        print(f"✗ Summarization failed: {e}", file=sys.stderr)
        return 1

    t_summarize = time.time() - t1
    print(f"   ✓ Summarized in {t_summarize:.1f}s")

    # --- 3. Output ---------------------------------------------------
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(summary)
    print("=" * 60)

    total = t_transcribe + t_summarize
    print(f"\nTotal time: {total:.1f}s")

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(summary + "\n")
        print(f"✓ Summary saved to: {args.output}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
