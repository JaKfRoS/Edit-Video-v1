#!/usr/bin/env python3
"""Bangun voice over dari naskah: tiap baris disintesis terpisah (edge-tts), ekor diam dipotong,
disambung dengan jeda terkendali. Output: <out>.mp3 + <out>.words.json (waktu kata di timeline akhir).
Pakai: build_vo.py naskah.txt out.mp3 [voice] [rate] [pitch] [gap_detik]"""
import sys, asyncio, json, subprocess, os, certifi
certifi.where = lambda: "/root/.ccr/ca-bundle.crt"
import edge_tts

txt, out = sys.argv[1], sys.argv[2]
voice = sys.argv[3] if len(sys.argv) > 3 else "id-ID-ArdiNeural"
rate = sys.argv[4] if len(sys.argv) > 4 else "+0%"
pitch = sys.argv[5] if len(sys.argv) > 5 else "+0Hz"
GAP = float(sys.argv[6]) if len(sys.argv) > 6 else 0.12
TAIL = 0.12
tmp = out.rsplit(".", 1)[0] + "_parts"
os.makedirs(tmp, exist_ok=True)
lines = [l.strip() for l in open(txt) if l.strip()]

async def synth(i, line):
    c = edge_tts.Communicate(line, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    ws, p = [], f"{tmp}/p{i:02d}.mp3"
    with open(p, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio": f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                ws.append({"t": ch["text"], "start": ch["offset"] / 1e7, "end": (ch["offset"] + ch["duration"]) / 1e7})
    return p, ws

async def main():
    parts = [await synth(i, l) for i, l in enumerate(lines)]
    words, t, listf = [], 0.0, []
    for i, (p, ws) in enumerate(parts):
        keep = ws[-1]["end"] + TAIL
        w = f"{tmp}/p{i:02d}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p, "-t", f"{keep:.3f}", "-ar", "44100", "-ac", "1", w], check=True)
        for x in ws:
            words.append({"t": x["t"], "start": round(t + x["start"], 3), "end": round(t + x["end"], 3)})
        listf.append(w); t += keep
        if i < len(parts) - 1:
            g = f"{tmp}/g{i:02d}.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", str(GAP), g], check=True)
            listf.append(g); t += GAP
    open(f"{tmp}/list.txt", "w").write("".join(f"file '{os.path.abspath(x)}'\n" for x in listf))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt",
                    "-c:a", "libmp3lame", "-b:a", "192k", out], check=True)
    json.dump(words, open(out.rsplit(".", 1)[0] + ".words.json", "w"), ensure_ascii=False, indent=1)
    print(f"{out}: {t:.2f}s, {len(words)} kata, voice={voice} rate={rate} pitch={pitch}")
asyncio.run(main())
