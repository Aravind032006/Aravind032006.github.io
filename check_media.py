"""Checks that every file named in media/list.js really exists in the media folder.
Run inside your site folder (the one holding index.html and media/):   py check_media.py
"""
import json, re
from pathlib import Path
root = Path(".")
txt = (root / "media" / "list.js").read_text(encoding="utf-8")
items = json.loads(re.search(r"window\.MEDIA\s*=\s*(\[.*\]);", txt, re.S).group(1))
missing = []
for it in items:
    for key in ("src", "thumb"):
        p = it.get(key)
        if p and not (root / p).is_file():
            missing.append(p)
print(f"{len(items)} items in list.js, {len(missing)} missing file(s).")
for m in missing[:60]:
    print("  missing:", m)
if missing:
    print("\nCopy these into the media folder, or run the converter again and replace list.js.")
