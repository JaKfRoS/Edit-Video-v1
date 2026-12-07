#!/usr/bin/env python3
"""Tempel overlay uji di atas frame base, susun jadi contact sheet. Pakai: overlay_check.py out.jpg t1 t2 ..."""
import subprocess, sys
from PIL import Image, ImageDraw
out, ts = sys.argv[1], sys.argv[2:]
tiles = []
for t in ts:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", t, "-i", "work_vo/base.mp4", "-frames:v", "1", "work_vo/t/b.png"], check=True)
    b = Image.open("work_vo/t/b.png").convert("RGBA"); o = Image.open(f"work_vo/t/o_{t}.png").convert("RGBA")
    b.alpha_composite(o); b = b.convert("RGB"); d = ImageDraw.Draw(b)
    for y in (220, 1384): d.line([(0, y), (1080, y)], fill=(255, 60, 60), width=3)
    d.line([(852, 0), (852, 1920)], fill=(60, 120, 255), width=3)
    d.text((10, 10), t, fill=(255, 255, 0))
    tiles.append(b.resize((405, 720)))
cols = 4; rows = (len(tiles) + cols - 1) // cols
s = Image.new("RGB", (405 * cols, 720 * rows), (20, 20, 20))
for i, im in enumerate(tiles): s.paste(im, ((i % cols) * 405, (i // cols) * 720))
s.save(out, quality=88); print(s.size)
