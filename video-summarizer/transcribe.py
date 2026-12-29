"""
transcribe.py — Extract audio, optionally split video, and transcribe with faster-whisper.
"""

import os
import subprocess
import tempfile
import glob
from dataclasses import dataclass
from typing import Optional, List, Tuple


@dataclass
class ChunkResult:
    text: str
    duration_seconds: float
    index: int
    label: str
    language: str = "auto"
    confidence: float = 0.0


@dataclass
class TranscriptionResult:
    text: str
    duration_seconds: float
    language: str
    confidence: float
    segments: List[str]


def split_video(
    video_path: str,
    segment_seconds: int = 600,
    work_dir: Optional[str] = None,
) -> Tuple[str, List[str]]:
    """
    Split a video into segment files using ffmpeg (stream copy, no re-encode).

    Returns (work_dir, list_of_segment_paths).
    """
    if work_dir is None:
        work_dir = tempfile.mkdtemp(prefix="vs_split_")

    seg_prefix = os.path.join(work_dir, "seg_%04d.mp4")

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-c", "copy",
        "-f", "segment",
        "-segment_time", str(segment_seconds),
        seg_prefix,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg split failed: {result.stderr.strip()}")

    segments = sorted(glob.glob(os.path.join(work_dir, "seg_*.mp4")))
    if not segments:
        raise RuntimeError("ffmpeg produced no segments")

    return work_dir, segments


def extract_audio(video_path: str, output_wav: Optional[str] = None) -> str:
    """Use ffmpeg to extract audio from an arbitrary video file into a .wav."""
    if output_wav is None:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            output_wav = f.name

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        "-c:a", "pcm_s16le",
        output_wav,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg extract failed: {result.stderr.strip()}")

    return output_wav


def transcribe_audio(
    audio_path: str,
    model_name: str = "medium",
    language: Optional[str] = None,
    device: str = "cuda",
    compute_type: str = "float16",
) -> TranscriptionResult:
    """
    Run faster-whisper on a given audio file.
    """
    from faster_whisper import WhisperModel

    model = WhisperModel(
        model_name,
        device=device,
        compute_type=compute_type,
    )

    segments, info = model.transcribe(audio_path, language=language)

    seg_texts: List[str] = []
    for segment in segments:
        seg_texts.append(segment.text.strip())

    full_text = "\n".join(seg_texts).strip()

    return TranscriptionResult(
        text=full_text,
        duration_seconds=info.duration,
        language=info.language,
        confidence=info.language_probability,
        segments=seg_texts,
    )


def transcribe_single(
    video_path: str,
    model_name: str = "medium",
    language: Optional[str] = None,
    device: str = "cuda",
    compute_type: str = "float16",
) -> TranscriptionResult:
    """
    High-level: one video file → one transcription. Cleans up temp audio.
    """
    temp_wav: Optional[str] = None
    try:
        temp_wav = extract_audio(video_path)
        return transcribe_audio(
            temp_wav,
            model_name=model_name,
            language=language,
            device=device,
            compute_type=compute_type,
        )
    finally:
        if temp_wav and os.path.exists(temp_wav):
            os.unlink(temp_wav)


def transcribe_split(
    video_path: str,
    model_name: str = "medium",
    language: Optional[str] = None,
    device: str = "cuda",
    compute_type: str = "float16",
    segment_seconds: int = 600,
) -> List[ChunkResult]:
    """
    Split video into N-second segments → transcribe each → return list of ChunkResult.
    """
    work_dir, segments = split_video(video_path, segment_seconds)

    chunks: List[ChunkResult] = []
    try:
        for idx, seg_path in enumerate(segments):
            temp_wav: Optional[str] = None
            try:
                temp_wav = extract_audio(seg_path)
                result = transcribe_audio(
                    temp_wav,
                    model_name=model_name,
                    language=language,
                    device=device,
                    compute_type=compute_type,
                )
            finally:
                if temp_wav and os.path.exists(temp_wav):
                    os.unlink(temp_wav)

            start_s = idx * segment_seconds
            end_s = min((idx + 1) * segment_seconds, result.duration_seconds)
            label = f"chunk_{idx:03d} ({_fmt(start_s)}-{_fmt(end_s)})"

            chunks.append(ChunkResult(
                text=result.text,
                duration_seconds=result.duration_seconds,
                index=idx,
                label=label,
                language=result.language,
                confidence=result.confidence,
            ))
    finally:
        # clean up segment files
        for seg in segments:
            if os.path.exists(seg):
                os.unlink(seg)
        os.rmdir(work_dir)

    return chunks


def merge_chunks(chunks: List[ChunkResult]) -> TranscriptionResult:
    """Merge multiple ChunkResult into a single TranscriptionResult."""
    all_text = "\n\n".join(c.text for c in chunks if c.text.strip())
    total_duration = sum(c.duration_seconds for c in chunks)

    first = next((c for c in chunks if c.text.strip()), chunks[0])

    return TranscriptionResult(
        text=all_text,
        duration_seconds=total_duration,
        language=first.language,
        confidence=first.confidence,
        segments=[c.text for c in chunks],
    )


def _fmt(seconds: float) -> str:
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m:02d}:{s:02d}"
