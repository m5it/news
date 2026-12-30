
#!/usr/bin/env python3
import urllib.request, json
try:
    with urllib.request.urlopen("http://localhost:11434/api/show?model=lfm3-audio", timeout=30) as r:
        print(r.read().decode("utf-8","replace")[:2500])
except Exception as e:
    print("ERR", e)
