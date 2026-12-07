#!/usr/bin/env python3
"""TTS via edge-tts. Pakai: tts_edge.py <naskah.txt> <out.mp3> [voice] [rate] [pitch]
Trust proxy CA container lewat certifi (verifikasi TLS tetap aktif)."""
import sys, asyncio, certifi
certifi.where = lambda: "/root/.ccr/ca-bundle.crt"
import edge_tts

txt, out = sys.argv[1], sys.argv[2]
voice = sys.argv[3] if len(sys.argv) > 3 else "id-ID-ArdiNeural"
rate = sys.argv[4] if len(sys.argv) > 4 else "+0%"
pitch = sys.argv[5] if len(sys.argv) > 5 else "+0Hz"

async def main():
    c = edge_tts.Communicate(open(txt).read().strip(), voice, rate=rate, pitch=pitch,
                             boundary="WordBoundary")
    words = []
    with open(out, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append({"t": ch["text"], "start": ch["offset"] / 1e7,
                              "end": (ch["offset"] + ch["duration"]) / 1e7})
    import json
    json.dump(words, open(out.rsplit(".", 1)[0] + ".words.json", "w"), ensure_ascii=False, indent=1)
asyncio.run(main())
