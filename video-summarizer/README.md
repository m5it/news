# Video Summarizer

Summarize any video file: extract audio → transcribe (Whisper) → summarize (LLM).
**Soporte para español / English support.**

## Pipeline

```
video → ffmpeg (audio) → faster-whisper (text) → Ollama/OpenAI (summary)

Long videos:
video → ffmpeg (split) → N×(ffmpeg audio → whisper) → merge
          → LLM (per-chunk summaries) → LLM (final consolidation)
```

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com) running locally
- [ffmpeg](https://ffmpeg.org) in `PATH`
- NVIDIA GPU with 16 GB VRAM (for `--device cuda`; CPU also works)

## Setup

```bash
pip install -r requirements.txt
ollama pull llama3.1:8b
ffmpeg -version   # verify ffmpeg is in PATH
```

## Usage

### Spanish (default for Spain)

```bash
# Auto-detect language, Whisper medium on GPU, Ollama local
python main.py video.mp4 --language es

# Save summary + full transcript
python main.py video.mp4 --language es --output resumen.txt --save-transcript

# Very long video (e.g. 2-hour podcast) — split into 10-min segments
python main.py video.mp4 --language es --split --segment-seconds 600

# Faster Whisper model (smaller, less accurate)
python main.py video.mp4 --language es --model small

# Transcript only (no LLM summarization)
python main.py video.mp4 --language es --transcript-only

# Transcript only + save to file
python main.py video.mp4 --language es --transcript-only --output transcript.txt
```

### English

```bash
python main.py video.mp4 --language en
python main.py video.mp4 --language en --backend openai --llm-model gpt-4o-mini
```

### CPU mode (no GPU)

```bash
python main.py video.mp4 --language es --device cpu
```

## CLI Options

| Flag | Default | Description |
|---|---|---|
| `--model` | `medium` | Whisper: `tiny\|base\|small\|medium\|large-v2` |
| `--language` | auto | ISO-639-1 code: `es`, `en`, `fr`, `de`, `it`, `pt`, `ja`, `ru`, `ar`, etc. |
| `--backend` | `ollama` | `ollama` (local) or `openai` (API) |
| `--llm-model` | `llama3.1:8b` | Model for the summarizer |
| `--max-tokens` | `500` | Max tokens per summary segment |
| `--temperature` | `0.3` | Sampling temperature |
| `--device` | `cuda` | Whisper device: `cuda` or `cpu` |
| `--output` | — | Write output (summary or transcript) to a file |
| `--save-transcript` | off | Save full transcript to `<video>.transcript.txt` |
| `--transcript-only` | off | Skip summarization — only output the transcript |
| `--split` | off | Split video into segments before transcription |
| `--segment-seconds` | `600` | Seconds per segment when `--split` is used (60–1800) |

## Project Layout

```
video-summarizer/
├── main.py          # CLI entry point
├── transcribe.py    # ffmpeg + faster-whisper (+ splitting)
├── summarize.py     # Ollama / OpenAI (+ two-pass consolidation)
├── requirements.txt
└── README.md
```

## Tips

- **Spanish**: `--language es` gives the best accuracy. Auto-detect also works well.
- **Long videos** (> 30 min): use `--split --segment-seconds 600` to avoid memory pressure.
- **Quality vs speed**: `--model medium` is the sweet spot on a 16 GB GPU.
- **Transcript only**: use `--transcript-only` when you just need raw speech-to-text (no LLM cost).
- **OpenAI**: set `OPENAI_API_KEY` env var before running `--backend openai`.
