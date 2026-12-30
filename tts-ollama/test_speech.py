#!/usr/bin/env python3
import urllib.request, urllib.error, json

def call():
    url = "http://localhost:11434/v1/audio/speech"
    payload = {"model": "lfm3-audio", "input": "hola mundo", "voice": "default", "response_format": "wav"}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = r.read()
            ctype = r.headers.get("content-type", "")
            print("STATUS:", r.status)
            print("CONTENT-TYPE:", ctype)
            print("BYTES:", len(body))
            print("FIRST 16 BYTES (hex):", body[:16].hex())
            # WAV magic: RIFF....WAV
            if body[:4] == b"RIFF" and b"WAVE" in body[:128]:
                print("=> WAV AUDIO  ✅")
            elif body[:1].lower() == b"{":
                print("=> JSON TEXT (completion) — not speech ❌")
            else:
                print("=> UNKNOWN binary")
            return body
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.reason)
        print("BODY:", e.read().decode("utf-8","replace")[:1500])
    except Exception as e:
        print("ERROR:", e)

call()
