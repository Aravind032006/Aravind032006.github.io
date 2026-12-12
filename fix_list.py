"""Rebuild media/list.js from whatever valid entries it still contains.

Run from the repo folder (the one that contains the media folder):
    python fix_list.py

- keeps only images (videos are skipped for now)
- drops entries whose files are missing in media/
- removes duplicates
- writes a clean media/list.js (the old one is saved as media/list.js.bak)
"""
import json, os, re, shutil, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(ROOT, "media", "list.js")
if not os.path.exists(LIST):
    sys.exit("Cannot find media/list.js - run this from the repo folder.")

text = open(LIST, encoding="utf-8", errors="replace").read()
shutil.copyfile(LIST, LIST + ".bak")

# Every entry is a flat {...} object, so pull them out one by one.
objs = re.findall(r"\{[^{}]*\}", text)
good, seen, bad_json, missing, videos = [], set(), 0, 0, 0
for o in objs:
    try:
        g = json.loads(o)
    except Exception:
        bad_json += 1
        continue
    if not isinstance(g, dict) or "src" not in g or "thumb" not in g:
        continue
    if g.get("kind") == "video" or str(g["src"]).lower().endswith(".mp4"):
        videos += 1
        continue
    if g["src"] in seen:
        continue
    if not (os.path.exists(os.path.join(ROOT, g["src"])) and
            os.path.exists(os.path.join(ROOT, g["thumb"]))):
        missing += 1
        continue
    seen.add(g["src"])
    g["kind"] = "image"
    good.append(g)

with open(LIST, "w", encoding="utf-8") as f:
    f.write("window.MEDIA=" + json.dumps(good, ensure_ascii=False) + ";\n")

print(f"entries found:      {len(objs)}")
print(f"kept (images):      {len(good)}")
print(f"videos skipped:     {videos}")
print(f"missing files:      {missing}")
print(f"unreadable entries: {bad_json}")
print("Saved media/list.js (old copy: media/list.js.bak)")
