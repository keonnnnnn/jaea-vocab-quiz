#!/usr/bin/env python3
"""Generate the 12 word MP3s for the Jaea vocab quiz (US English, clear & slightly slow)."""
import asyncio
import os

import edge_tts

VOICE = "en-US-AriaNeural"
RATE = "-12%"

WORDS = [
    ("ingredient", "ingredient"),
    ("vegetarian", "vegetarian"),
    ("planet", "planet"),
    ("farmland", "farmland"),
    ("cut down", "cut-down"),
    ("heart", "heart"),
    ("blend", "blend"),
    ("add", "add"),
    ("process", "process"),
    ("produce", "produce"),
    ("harm", "harm"),
    ("room", "room"),
]

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio")


async def main():
    os.makedirs(OUT, exist_ok=True)
    for text, slug in WORDS:
        dest = os.path.join(OUT, slug + ".mp3")
        for attempt in range(3):
            try:
                comm = edge_tts.Communicate(text, VOICE, rate=RATE)
                await comm.save(dest)
                size = os.path.getsize(dest)
                print(f"{slug:14s} {size:7d} bytes")
                if size > 2048:
                    break
                print(f"  too small, retry {attempt+1}")
            except Exception as e:  # noqa: BLE001
                print(f"{slug}: attempt {attempt+1} failed: {e}")
                await asyncio.sleep(2)
        else:
            raise SystemExit(f"failed: {slug}")


if __name__ == "__main__":
    asyncio.run(main())
