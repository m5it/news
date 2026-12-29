"""
summarize.py — Summarize a transcript using an LLM (Ollama local or API).

Supports:
  - Single-pass summarization (short transcripts)
  - Two-pass: split → per-chunk summary → final consolidation (long transcripts)
"""

import os
import requests
from typing import Optional, List


def summarize_ollama(
    transcript: str,
    model: str = "llama3.1:8b",
    max_tokens: int = 500,
    temperature: float = 0.3,
) -> str:
    """
    Summarize using a local Ollama model.
    """
    prompt = (
        "You are a professional editor. Summarize the following transcript "
        "into a clear, well-structured summary. "
        "Include key points, main arguments, and any notable details. "
        "Keep it concise and readable.\n\n"
        "Transcript:\n"
        f"{transcript}\n\n"
        "Summary:"
    )

    resp = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "stream": False,
            "max_tokens": max_tokens,
            "temperature": temperature,
        },
        timeout=180,
    )
    resp.raise_for_status()
    return resp.json()["response"].strip()


def summarize_openai(
    transcript: str,
    model: str = "gpt-4o-mini",
    max_tokens: int = 500,
    temperature: float = 0.3,
    api_key: Optional[str] = None,
) -> str:
    """
    Summarize using the OpenAI API.
    """
    api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        raise RuntimeError("No OPENAI_API_KEY env var set and no api_key argument provided.")

    prompt = (
        "You are a professional editor. Summarize the following transcript "
        "into a clear, well-structured summary. "
        "Include key points, main arguments, and any notable details. "
        "Keep it concise and readable.\n\n"
        "Transcript:\n"
        f"{transcript}\n\n"
        "Summary:"
    )

    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        },
        timeout=180,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def _llm_call(
    text: str,
    backend: str,
    model: str,
    max_tokens: int,
    temperature: float,
    api_key: Optional[str] = None,
) -> str:
    """Dispatch a single summarization call to the chosen backend."""
    if backend == "ollama":
        return summarize_ollama(text, model=model, max_tokens=max_tokens,
                                 temperature=temperature)
    elif backend == "openai":
        return summarize_openai(text, model=model, max_tokens=max_tokens,
                                temperature=temperature, api_key=api_key)
    else:
        raise ValueError(f"Unknown backend '{backend}'. Use 'ollama' or 'openai'.")


def _estimate_tokens(text: str) -> int:
    """
    Rough token estimate.
    Spanish averages ~0.75 tokens/char; English ~0.5.
    We use 0.75 as a safe upper bound.
    """
    return int(len(text) * 0.75)


def summarize(
    transcript: str,
    backend: str = "ollama",
    model: str = "llama3.1:8b",
    max_tokens: int = 500,
    temperature: float = 0.3,
    api_key: Optional[str] = None,
) -> str:
    """
    Summarize a transcript. Single-pass for short text.
    """
    return _llm_call(
        transcript,
        backend=backend,
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        api_key=api_key,
    )


def summarize_with_splitting(
    transcript: str,
    backend: str = "ollama",
    model: str = "llama3.1:8b",
    max_tokens: int = 500,
    temperature: float = 0.3,
    api_key: Optional[str] = None,
    max_chars_per_chunk: int = 15000,
    model_context_limit: int = 120000,   # ~120k token context for llama3.1:8b
) -> str:
    """
    Two-pass summarization for long transcripts:

      1. Split transcript into chunks of max_chars_per_chunk characters.
      2. Summarize each chunk individually.
      3. Final consolidation: feed all chunk summaries to the LLM
         for a single coherent final summary.

    If the full transcript fits within `model_context_limit` characters
    (roughly), it falls back to single-pass.
    """
    est_tokens = _estimate_tokens(transcript)

    # Single pass if it fits comfortably
    if est_tokens < model_context_limit // 4:
        return summarize(
            transcript, backend=backend, model=model,
            max_tokens=max_tokens, temperature=temperature, api_key=api_key,
        )

    # --- Two-pass: split → per-chunk → consolidate -------------------
    print(f"   Transcript is large (~{est_tokens} tokens). "
          f"Splitting into chunks of {max_chars_per_chunk} chars…")

    chunks: List[str] = []
    for i in range(0, len(transcript), max_chars_per_chunk):
        chunks.append(transcript[i:i + max_chars_per_chunk])

    print(f"   {len(chunks)} chunks to process.")

    chunk_summaries: List[str] = []
    for idx, chunk in enumerate(chunks, 1):
        print(f"     → Summarizing chunk {idx}/{len(chunks)}…")
        s = _llm_call(
            f"[Chunk {idx}/{len(chunks)}]\n{chunk}",
            backend=backend, model=model,
            max_tokens=max_tokens, temperature=temperature, api_key=api_key,
        )
        chunk_summaries.append(f"Chunk {idx}: {s}")

    # Final consolidation
    print("   → Consolidating all chunk summaries…")
    consolidation_prompt = (
        "You are a professional editor. Below are summaries of individual "
        "chunks from a long video transcript. Produce ONE final, coherent "
        "summary that covers the entire content.\n\n"
        f"{chr(10).join(chunk_summaries)}\n\n"
        "Final Summary:"
    )

    # Use a higher max_tokens for the consolidation step
    consolidated = _llm_call(
        consolidation_prompt,
        backend=backend, model=model,
        max_tokens=max_tokens * 2,  # allow more room for the final summary
        temperature=temperature, api_key=api_key,
    )
    return consolidated.strip()
