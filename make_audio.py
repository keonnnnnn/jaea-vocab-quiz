#!/usr/bin/env python3
"""Generate the Jaea vocab quiz MP3s (US English, clear & slightly slow).

Two sets of files go into ./audio:
  * {slug}.mp3      — the word alone            (en-US-AriaNeural, -12%)
  * def-{slug}.mp3  — the English definition    (en-US-AriaNeural, -10%)

    python3 make_audio.py            # both sets
    python3 make_audio.py --only def # definitions only
"""
import argparse
import asyncio
import os
import subprocess

import edge_tts

VOICE = "en-US-AriaNeural"
RATE_WORD = "-12%"
RATE_DEF = "-10%"

WORDS = [
    ("ingredient", "ingredient", "one of the foods used to make a dish"),
    ("vegetarian", "vegetarian", "a person who does not eat meat"),
    ("planet", "planet", "a very large round object in space that moves around a star"),
    ("farmland", "farmland", "a piece of land used to grow crops or raise animals for food"),
    ("cut down", "cut-down", "to make a tree fall by cutting it near the bottom"),
    ("heart", "heart", "the organ in your chest that pumps blood"),
    ("blend", "blend", "to fully mix things into a smooth substance"),
    ("add", "add", "to put something with one or more things"),
    ("process", "process", "a set of actions that are done in order to achieve a goal"),
    ("produce", "produce", "to make something to be sold"),
    ("harm", "harm", "to make something worse"),
    ("room", "room", "the amount of space that a thing needs"),
]

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio")


def probe(path):
    """Duration in seconds via ffprobe (also proves the file is real audio)."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True,
    )
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


async def synth(text, dest, rate, label):
    best = 0.0
    for attempt in range(3):
        try:
            comm = edge_tts.Communicate(text, VOICE, rate=rate)
            await comm.save(dest)
            size = os.path.getsize(dest)
            dur = probe(dest)
            if size > 2048 and dur > 0:
                print(f"{label:22s} {size:7d} bytes  {dur:5.2f}s")
                return
            print(f"  too small/short, retry {attempt + 1} ({size} bytes, {dur}s)")
        except Exception as e:  # noqa: BLE001
            print(f"{label}: attempt {attempt + 1} failed: {e}")
        await asyncio.sleep(2)
        best = max(best, 0.0)
    raise SystemExit(f"failed: {label}")


async def main(only):
    os.makedirs(OUT, exist_ok=True)
    for word, slug, definition in WORDS:
        if only in ("all", "word"):
            await synth(word, os.path.join(OUT, slug + ".mp3"), RATE_WORD, slug)
        if only in ("all", "def"):
            await synth(definition, os.path.join(OUT, "def-" + slug + ".mp3"),
                        RATE_DEF, "def-" + slug)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["all", "word", "def"], default="all")
    asyncio.run(main(ap.parse_args().only))
