#!/usr/bin/env python3
"""Mix VO + SFX halus ke video. Pakai: mix_broll_audio.py styled.mp4 vo.mp3 out.mp4"""
import subprocess, sys, os
SFX = "/root/.claude/skills/video-edit/assets/template/assets/sfx"
EV = [  # (detik, berkas, gain)  - selaras dgn kemunculan grafik di build_broll_overlay.py
    (0.10, "pop", .20), (1.90, "whoosh-short", .20), (2.75, "pop", .16), (3.95, "pop", .16),
    (6.00, "whoosh-short", .20), (6.15, "pop", .16), (7.55, "click", .18),
    (9.10, "whoosh-short", .20), (9.50, "pop", .16), (10.60, "pop", .16), (12.10, "pop", .16),
    (13.50, "impact-bass-1", .26),
    (14.30, "whoosh-short", .20), (15.60, "pop", .16), (16.95, "pop", .16),
    (18.30, "whoosh-short", .20), (18.35, "click", .18), (20.50, "sparkle", .18),
    (22.30, "whoosh-short", .20), (22.45, "click", .18), (24.30, "sparkle", .18),
    (25.30, "whoosh-short", .20), (25.40, "click", .18), (28.00, "click", .20), (28.90, "pop", .20),
]
src, vo, out = sys.argv[1:4]
miss = [e for e in EV if not os.path.exists(f"{SFX}/{e[1]}.mp3")]
if miss: sys.exit(f"SFX hilang: {miss}")
cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", src, "-i", vo]
for _, f, _ in EV: cmd += ["-i", f"{SFX}/{f}.mp3"]
fc = ["[1:a]aformat=sample_rates=48000:channel_layouts=mono,apad=whole_dur=30[vo]"]
for n, (t, f, g) in enumerate(EV, start=2):
    fc.append(f"[{n}:a]aformat=sample_rates=48000:channel_layouts=mono,volume={g},adelay={int(t*1000)}|{int(t*1000)}[s{n}]")
fc.append("[vo]" + "".join(f"[s{n}]" for n in range(2, len(EV) + 2)) +
          f"amix=inputs={len(EV)+1}:duration=first:normalize=0,alimiter=limit=0.95:level=disabled[ao]")
cmd += ["-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[ao]", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ac", "1", "-t", "30", "-movflags", "+faststart", out, "-y"]
sys.exit(subprocess.run(cmd).returncode)
