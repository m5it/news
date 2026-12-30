#!/usr/bin/env python3
import urllib.request, urllib.error

def fetch(url, label):
    try:
        req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
            print(f"===== {label} (OK) =====")
            print(body[:4500])
            return body
    except Exception as e:
        print(f"{label} ERROR: {e}")
        return None

# Try main then master
fetch("https://raw.githubusercontent.com/OnjLouis/ollamaSpeech/main/README.md", "README (main)") or \
fetch("https://raw.githubusercontent.com/OnjLouis/ollamaSpeech/master/README.md", "README (master)")
