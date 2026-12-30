#!/usr/bin/env python3
import urllib.request

def fetch(url, label):
    try:
        req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
            print(f"===== {label} =====")
            print(body[:6000])
    except Exception as e:
        print(f"{label} ERROR: {e}")

fetch("https://docs.ollama.com/capabilities/speech", "Ollama speech guide")
