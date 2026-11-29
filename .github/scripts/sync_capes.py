import hashlib
import io
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image

REPO = os.environ.get("GITHUB_REPOSITORY", "")
TOPIC = "astra-capes-" + hashlib.sha1(("astra-capes|" + REPO.lower()).encode("utf-8")).hexdigest()[:20]
ROOT = Path(__file__).resolve().parents[2]


def fetch(url, limit=400000):
    req = urllib.request.Request(url, headers={"User-Agent": "astra-capes-sync"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(limit + 1)


def name_of(uid):
    try:
        data = json.loads(fetch("https://sessionserver.mojang.com/session/minecraft/profile/" + uid, 20000))
        return data.get("name", "")
    except Exception:
        return None


def clean_png(data):
    im = Image.open(io.BytesIO(data))
    if im.format != "PNG":
        raise ValueError("not a png")
    w, h = im.size
    if w % 64 or h * 2 != w or not 64 <= w <= 512:
        raise ValueError("bad size %dx%d" % (w, h))
    out = io.BytesIO()
    im.convert("RGBA").save(out, "PNG")
    return out.getvalue()


def main():
    capes_file = ROOT / "capes.json"
    capes = json.loads(capes_file.read_text(encoding="utf-8")) if capes_file.exists() else {}
    (ROOT / "capes").mkdir(exist_ok=True)
    raw = fetch("https://ntfy.sh/%s/json?poll=1&since=12h" % TOPIC, 4000000).decode("utf-8", "replace")
    changed = 0
    for line in raw.splitlines():
        try:
            ev = json.loads(line)
            if ev.get("event") != "message" or ev.get("title") != "astra-cape":
                continue
            att = ev.get("attachment") or {}
            if not att.get("url") or int(att.get("size", 0)) > 200000:
                continue
            info = json.loads(ev.get("message", "{}"))
            uid = str(info.get("uuid", "")).lower()
            if not re.fullmatch(r"[0-9a-f]{32}", uid):
                continue
            real = name_of(uid)
            if real is None or real.lower() != str(info.get("name", "")).lower():
                print("skip", uid, "name mismatch")
                continue
            png = clean_png(fetch(att["url"], 200000))
            target = ROOT / "capes" / (uid + ".png")
            if target.exists() and target.read_bytes() == png:
                continue
            target.write_bytes(png)
            capes[uid] = "capes/%s.png" % uid
            changed += 1
            print("updated", real)
        except Exception as e:
            print("skip:", e)
    capes_file.write_text(json.dumps(dict(sorted(capes.items())), indent=2) + "\n", encoding="utf-8")
    print("changed", changed)


if __name__ == "__main__":
    sys.exit(main())
