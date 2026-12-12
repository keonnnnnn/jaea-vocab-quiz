#!/usr/bin/env python3
"""Verify the 12 word MP3s load and play from <audio> (local http server, mobile viewport)."""
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
SLUGS = ["ingredient", "vegetarian", "planet", "farmland", "cut-down", "heart",
         "blend", "add", "process", "produce", "harm", "room"]
WORDS = ["ingredient", "vegetarian", "planet", "farmland", "cut down", "heart",
         "blend", "add", "process", "produce", "harm", "room"]

audio_status = {}   # path -> last status
console_errors = []
page_errors = []
checks = []


def ok(name, cond, extra=""):
    checks.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(extra)) if not cond else ""))


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    class Quiet(handler.func):
        allow_reuse_address = True
        def log_message(self, *a):
            pass
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def main():
    httpd, port = serve()
    base = f"http://127.0.0.1:{port}/"
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))

        def on_response(r):
            if "/audio/" in r.url:
                audio_status[r.url.split("/audio/")[-1]] = r.status
        page.on("response", on_response)

        page.goto(base + "index.html")
        page.wait_for_selector(".modes")

        # ---- 1. word list: every one of the 12 speak buttons plays its own mp3 ----
        page.click('button.mode[data-mode="cards"]')
        page.wait_for_selector(".wcard")
        cards = page.query_selector_all(".wcard")
        ok("단어장 카드 12개", len(cards) == 12, len(cards))
        for i, (word, slug) in enumerate(zip(WORDS, SLUGS)):
            btn = cards[i].query_selector('button[data-act="speak"]')
            ok(f"카드 {i+1} {word!r} 발음 버튼 있음", btn is not None)
            if not btn:
                continue
            btn.click()
            page.wait_for_timeout(600)
            st = audio_status.get(slug + ".mp3")
            ok(f"카드 {i+1} {slug}.mp3 200", st == 200, st)
            state = page.evaluate("""(slug) => {
                const a = window.__probeAudio ? null : null;
                return null;
            }""", slug)
        # did the audio element actually play? inspect the last created element
        played = page.evaluate("""() => {
            const els = [];
            for (const k in window) {}
            return null;
        }""")

        # playback really happening: hook the elements created by the page
        page.evaluate("""() => {
            const OrigAudio = window.Audio;
            window.__audios = [];
            window.Audio = function(src){ const a = new OrigAudio(src); window.__audios.push(a); return a; };
        }""")
        page.click('button[data-act="home"]')
        page.wait_for_selector(".modes")
        page.click('button.mode[data-mode="cards"]')
        page.wait_for_selector(".wcard")
        cards = page.query_selector_all(".wcard")
        cards[0].query_selector('button[data-act="speak"]').click()
        page.wait_for_timeout(700)
        info = page.evaluate("""() => {
            const a = (window.__audios || []).slice(-1)[0];
            if (!a) return null;
            return {src: a.currentSrc || a.src, paused: a.paused, t: a.currentTime, dur: a.duration, err: a.error ? a.error.code : null};
        }""")
        ok("실제 <audio> 재생 중(paused=false, currentTime>0)", bool(info) and info["paused"] is False and info["t"] > 0, info)

        # ---- 2. meaning quiz: correct answer auto-plays, wrong-answer screen button works ----
        page.click('button[data-act="home"]')
        page.click('button.mode[data-mode="meaning"]')
        page.wait_for_selector(".qcard")
        word = page.inner_text(".qword").strip()
        slug = word.lower().replace(" ", "-")
        page.evaluate("window.__audios = []")
        page.query_selector('.qrow button[data-act="speak"]').click()
        page.wait_for_timeout(700)
        ok(f"뜻 맞히기 {slug}.mp3 요청 200", audio_status.get(slug + ".mp3") == 200, audio_status.get(slug + ".mp3"))
        info = page.evaluate("""() => { const a=(window.__audios||[]).slice(-1)[0]; return a?{paused:a.paused,t:a.currentTime,src:a.currentSrc}:null; }""")
        ok("뜻 맞히기 발음 재생", bool(info) and info["paused"] is False and info["t"] > 0, info)

        # answer correctly -> auto speak
        page.evaluate("window.__audios = []")
        opts = page.query_selector_all(".opt")
        correct_idx = page.evaluate("""() => {
            const btns=[...document.querySelectorAll('.opt')];
            return btns.findIndex(b=>b.textContent.trim()===window.__kr);
        }""") if False else None
        # find the correct option by clicking until feedback shows 정답 (single question, try each text against WORDS map)
        kr = page.evaluate("""(w) => {
            const K={'ingredient':'재료','vegetarian':'채식주의자','planet':'행성','farmland':'농지','cut down':'(나무를 잘라) 쓰러뜨리다','heart':'심장','blend':'섞다, 혼합하다','add':'첨가하다','process':'과정','produce':'생산하다','harm':'해치다','room':'자리, 공간'};
            return K[w];
        }""", word)
        idx = page.evaluate("""(kr) => [...document.querySelectorAll('.opt')].findIndex(b => b.textContent.includes(kr))""", kr)
        ok("뜻 맞히기 정답 보기 찾음", idx >= 0, idx)
        if idx >= 0:
            page.query_selector_all(".opt")[idx].click()
            page.wait_for_timeout(800)
            info = page.evaluate("""() => { const a=(window.__audios||[]).slice(-1)[0]; return a?{paused:a.paused,t:a.currentTime,src:a.currentSrc}:null; }""")
            ok("정답 후 자동 발음 재생", bool(info) and info["paused"] is False and info["t"] > 0, info)

        # ---- 3. spelling: input + speak button ----
        page.click('button[data-act="quit"]')
        page.click('button.mode[data-mode="spelling"]')
        page.wait_for_selector("#spell")
        sw = page.inner_text(".krbig").strip()
        # map kr -> word
        page.evaluate("window.__audios = []")
        page.query_selector('.qrow button[data-act="speak"]').click()
        page.wait_for_timeout(700)
        info = page.evaluate("""() => { const a=(window.__audios||[]).slice(-1)[0]; return a?{paused:a.paused,t:a.currentTime,src:a.currentSrc}:null; }""")
        ok("스펠링 발음 재생(" + sw + ")", bool(info) and info["paused"] is False and info["t"] > 0, info)

        # ---- 4. definition: answer then speak the answer word ----
        page.click('button[data-act="quit"]')
        page.click('button.mode[data-mode="definition"]')
        page.wait_for_selector(".qcard")
        page.query_selector_all(".opt")[0].click()
        page.wait_for_timeout(300)
        ok("영영풀이 정답 후 발음 버튼 생김", page.query_selector('.qrow button[data-act="speak"]') is not None)
        page.evaluate("window.__audios = []")
        page.query_selector('.qrow button[data-act="speak"]').click()
        page.wait_for_timeout(700)
        info = page.evaluate("""() => { const a=(window.__audios||[]).slice(-1)[0]; return a?{paused:a.paused,t:a.currentTime,src:a.currentSrc}:null; }""")
        ok("영영풀이 발음 재생", bool(info) and info["paused"] is False and info["t"] > 0, info)

        # ---- 5. result screen: wrong words have working speak buttons ----
        page.click('button[data-act="quit"]')
        page.click('button.mode[data-mode="meaning"]')
        page.wait_for_selector(".qcard")
        for i in range(12):
            page.query_selector_all(".opt")[3].click()   # deliberately wrong most of the time
            page.wait_for_timeout(120)
            nb = page.query_selector('button[data-act="next"]')
            if nb:
                nb.click()
                page.wait_for_timeout(120)
        page.wait_for_selector(".result")
        rows = page.query_selector_all(".wrow2")
        ok("성적표 틀린 단어 줄 있음", len(rows) > 0, len(rows))
        if rows:
            page.evaluate("window.__audios = []")
            rows[0].query_selector('button[data-act="speak"]').click()
            page.wait_for_timeout(700)
            info = page.evaluate("""() => { const a=(window.__audios||[]).slice(-1)[0]; return a?{paused:a.paused,t:a.currentTime,src:a.currentSrc}:null; }""")
            ok("성적표 발음 재생", bool(info) and info["paused"] is False and info["t"] > 0, info)

        # ---- 6. no console errors, every mp3 served 200 ----
        ok("console 에러 0건", len(console_errors) == 0, console_errors)
        ok("page 에러 0건", len(page_errors) == 0, page_errors)
        missing = [s for s in SLUGS if audio_status.get(s + ".mp3") != 200]
        ok("12개 mp3 모두 200", not missing, missing)

        browser.close()
    httpd.shutdown()

    failed = [n for n, c in checks if not c]
    print("\n결과: %d/%d 통과" % (len(checks) - len(failed), len(checks)))
    if failed:
        print("실패:", failed)
        sys.exit(1)


if __name__ == "__main__":
    main()
