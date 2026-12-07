"""Turns every photo and video in a folder into web-sized copies for the portfolio.

1. Put this file in an empty folder, for example  portfolio-build
2. Put your downloaded Drive files in  portfolio-build/originals
   (files inside originals/Personal go to the Personal page; all others go to Stills & Frames)
3. Run:  python prepare_media.py
Originals are only read, never changed. Results are written to  portfolio-build/media
"""
import hashlib, json, subprocess, sys
from pathlib import Path
try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Missing tools. Run:  python -m pip install pillow pillow-heif rawpy imageio-ffmpeg")
BLOCKED = []
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except Exception as e:
    pillow_heif = None; BLOCKED.append("HEIC reader (" + str(e)[:60] + ")")
try:
    import rawpy
except Exception as e:
    rawpy = None; BLOCKED.append("DNG reader (" + str(e)[:60] + ")")
try:
    import imageio_ffmpeg
except Exception as e:
    sys.exit("Video tool unavailable: " + str(e))

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
HERE = Path(__file__).resolve().parent
SRC, OUT = HERE / "originals", HERE / "media"
PHOTO = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
VIDEO = {".mp4", ".mov", ".m4v"}

def digest(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:16]

def save_jpg(im, path, side, quality):
    c = im.copy()
    c.thumbnail((side, side), Image.LANCZOS)
    c.save(path, "JPEG", quality=quality, optimize=True, progressive=True)   # no EXIF, so no GPS location
    return c.size

def photo(p, name):
    if p.suffix.lower() in (".heic", ".heif") and pillow_heif is None:
        raise RuntimeError("HEIC reader is blocked by Windows; convert this file to JPG first")
    if p.suffix.lower() == ".dng":
        if rawpy is None:
            raise RuntimeError("DNG reader is blocked by Windows")
        with rawpy.imread(str(p)) as raw:
            im = Image.fromarray(raw.postprocess(use_camera_wb=True))
    else:
        with Image.open(p) as f:
            im = ImageOps.exif_transpose(f).convert("RGB")
    save_jpg(im, OUT / f"{name}.jpg", 1600, 80)
    w, h = save_jpg(im, OUT / f"{name}_t.jpg", 600, 72)
    return dict(kind="image", src=f"media/{name}.jpg", thumb=f"media/{name}_t.jpg", w=w, h=h)

def run(*args):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *map(str, args)], check=True)

def video(p, name):
    out, thumb = OUT / f"{name}.mp4", OUT / f"{name}_t.jpg"
    # try 720p first, then smaller, until the file is under 95 MB (GitHub refuses files over 100 MB)
    for side, crf in ((1280, 28), (960, 31), (640, 34)):
        if out.exists() and out.stat().st_size < 95e6:
            break
        part = OUT / f"{name}_part.mp4"
        run("-i", p, "-map_metadata", "-1",
            "-vf", f"scale='min({side},iw)':'min({side},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
            "-c:v", "libx264", "-crf", crf, "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", part)
        part.replace(out)
    if out.stat().st_size >= 95e6:
        out.unlink()
        raise RuntimeError("still over 95 MB after compressing; upload it to YouTube instead")
    run("-i", out, "-frames:v", "1", thumb)
    with Image.open(thumb) as f:
        w, h = save_jpg(f.convert("RGB"), thumb, 600, 72)
    return dict(kind="video", src=f"media/{name}.mp4", thumb=f"media/{name}_t.jpg", w=w, h=h)

def main():
    if not SRC.is_dir():
        sys.exit(f"Create this folder and put your files in it: {SRC}")
    OUT.mkdir(exist_ok=True)
    files = sorted((p for p in SRC.rglob("*") if p.is_file()), key=lambda p: p.name, reverse=True)
    # a RAW file with a normal photo of the same name is the same shot
    shots = {(p.parent, p.stem.lower()) for p in files if p.suffix.lower() in PHOTO}
    items, seen, failed, same_shot, copies, other = [], set(), [], 0, 0, []
    for n, p in enumerate(files, 1):
        ext = p.suffix.lower()
        if ext not in PHOTO | VIDEO | {".dng"}:
            other.append(p.name); continue
        if ext == ".dng" and (p.parent, p.stem.lower()) in shots:
            same_shot += 1; continue
        print(f"[{n}/{len(files)}] {p.name}", flush=True)
        try:
            key = digest(p)
            if key in seen:
                copies += 1; continue
            name = "m" + key
            done = OUT / f"{name}.json"          # lets you stop and run again without redoing work
            if done.exists():
                item = json.loads(done.read_text())
            else:
                item = video(p, name) if ext in VIDEO else photo(p, name)
                done.write_text(json.dumps(item))
            seen.add(key)
            personal = "personal" in [x.lower() for x in p.relative_to(SRC).parts[:-1]]
            item.update(title="", space="personal" if personal else "pro",
                        album=("Moments" if personal else "Videography" if ext in VIDEO else "Photography"))
            items.append(item)
        except Exception as e:
            failed.append(f"{p.name}: {e}")
    (OUT / "list.js").write_text("window.MEDIA=" + json.dumps(items) + ";\n", encoding="utf-8")
    keep = {Path(i[k]).name for i in items for k in ("src", "thumb")}
    for f in list(OUT.glob("m*.jpg")) + list(OUT.glob("m*.mp4")):
        if f.name not in keep:
            f.unlink()                            # removes web copies of originals you deleted
    size = sum(f.stat().st_size for f in OUT.iterdir() if f.suffix != ".json")
    print(f"\nAdded {len(items)} items ({size/1e6:.0f} MB).")
    print(f"RAW files skipped because the same shot has a normal photo: {same_shot}. Exact copies skipped: {copies}.")
    if other: print("Not photos or videos:", ", ".join(other))
    if BLOCKED: print("Blocked by Windows:", "; ".join(BLOCKED))
    if failed: print("COULD NOT CONVERT:\n  " + "\n  ".join(failed))
    if size > 900e6: print("WARNING: close to or over GitHub Pages' 1 GB site limit. Move large videos to YouTube.")

if __name__ == "__main__":
    main()
