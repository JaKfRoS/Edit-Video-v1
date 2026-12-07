#!/usr/bin/env python3
"""Reel B-roll + VO: susun klip kolam jadi 1080x1920 30fps, tiap segmen dipaku ke blok VO.
Segmen = (klip, src_mulai, src_selesai, tl_mulai, tl_selesai, z0, z1, cx, cy).
Zoom: scale(eval=frame)+crop ukuran tetap (bukan zoompan). Output: work_vo/base.mp4"""
import subprocess, sys
D = "work_vo/clips"
TOTAL = 30.0
SEGS = [
    ("c02", 0.00, 1.90,  0.0,  1.9, 1.00, 1.12, 540, 960),
    ("c03", 0.00, 4.10,  1.9,  6.0, 1.00, 1.15, 540, 1000),
    ("c02", 1.90, 4.33,  6.0,  9.1, 1.25, 1.10, 420, 1150),
    ("c05", 0.00, 5.20,  9.1, 14.3, 1.00, 1.12, 540, 1150),
    ("c06", 0.00, 4.00, 14.3, 18.3, 1.25, 1.15, 420, 1350),
    ("c03", 0.30, 4.30, 18.3, 22.3, 1.50, 1.30, 560, 1250),
    ("c06", 1.50, 4.50, 22.3, 25.3, 1.60, 1.40, 420, 1450),
    ("c02", 0.00, 4.33, 25.3, 30.0, 1.00, 1.10, 540, 1000),
]
GRADE = ("eq=saturation=1.12:contrast=1.07:brightness=0.01,"
         "colorbalance=rs=0.05:gs=0.01:bs=-0.045:rm=0.03:bm=-0.02,"
         "unsharp=5:5:0.6:5:5:0.0,vignette=PI/6")
cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-stats"]
for s in SEGS:
    cmd += ["-i", f"{D}/{s[0]}.mp4"]
fc = []
for i, (c, a, b, t0, t1, z0, z1, cx, cy) in enumerate(SEGS):
    dur, sdur = t1 - t0, b - a
    k = dur / sdur
    Z = f"({z0}+({z1}-{z0})*clip(t/{dur},0,1))"
    fc.append(
        f"[{i}:v]trim=start={a}:end={b},setpts=(PTS-STARTPTS)*{k:.5f},fps=30,"
        f"scale=1080:1920:flags=lanczos,"
        f"scale=w='2*round(540*{Z})':h='2*round(960*{Z})':eval=frame:flags=lanczos,"
        f"crop=1080:1920:x='clip({cx}*{Z}-540,0,iw-1080)':y='clip({cy}*{Z}-960,0,ih-1920)',"
        f"setsar=1,trim=duration={dur},setpts=PTS-STARTPTS[v{i}]")
n = len(SEGS)
fc.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,{GRADE},format=yuv420p[vo]")
cmd += ["-filter_complex", ";".join(fc), "-map", "[vo]", "-t", str(TOTAL),
        "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-r", "30", "-fps_mode", "cfr",
        "-pix_fmt", "yuv420p", "work_vo/base.mp4", "-y"]
sys.exit(subprocess.run(cmd).returncode)
