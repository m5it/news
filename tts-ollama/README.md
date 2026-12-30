# tts-ollama

Turn text into speech using an **Ollama TTS model** (e.g. `lfm3-audio`).
**Zero dependencies** — Python standard library only. No `pip install`.

## Requirements

- Python 3.9+
- Ollama running (default `localhost:11434`)
- A TTS-capable model pulled, e.g. `ollama pull lfm3-audio`
- Optional: `play`/`aplay` to hear the result

## Usage

```bash
# basic (saves <text>.wav)
python tts.py "hola mundo"

# choose output file
python tts.py "hola" -o hola.wav

# pick a voice (list them with: ollama show lfm3-audio)
python tts.py "hola" --voice female-american-english

# remote Ollama server (e.g. a Mac)
python tts.py "hola" --host 192.168.1.50 --port 11434
```

Then:
```bash
play hola.wav        # or: aplay hola.wav
```

## Notes

- The script saves the **raw** API response to the `.wav` file and prints the
  `Content-Type`. If it says `application/json`, the model answered in **text**
  (completion) mode, not speech — you'll need to trigger the model's `speech`
  capability (exact param is model-specific).
- Voice names come from the model's `Voices` list (`ollama show <model>`).
