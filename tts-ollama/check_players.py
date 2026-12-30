
import shutil
for p in ("paplay", "pw-play", "aplay", "ffplay", "play"):
    print(p, "->", shutil.which(p))
