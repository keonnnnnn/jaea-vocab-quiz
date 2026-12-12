#!/usr/bin/env python3
"""Verify the tappable English definitions: every def button plays audio/def-{slug}.mp3.

    python3 test_def.py                     # live GitHub Pages URL
    python3 test_def.py --local             # serve this folder and test it
    python3 test_def.py --url <page url>
"""
import argparse
import functools
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
LIVE = "https://keonnnnnn.github.io/jaea-vocab-quiz/"

# word, slug, English definition, Korean meaning
WORDS = [
    ("ingredient", "ingredient", "one of the foods used to make a dish", "재료"),
    ("vegetarian", "vegetarian", "a person who does not eat meat", "채식주의자"),
    ("planet", "planet", "a very large round object in space that moves around a star", "행성"),
    ("farmland", "farmland", "a piece of land used to grow crops or raise animals for food", "농지"),
    ("cut down", "cut-down", "to make a tree fall by cutting it near the bottom", "(나무를 잘라) 쓰러뜨리다"),
    ("heart", "heart", "the organ in your chest that pumps blood", "심장"),
    ("blend", "blend", "to fully mix things into a smooth substance", "섞다, 혼합하다"),
    ("add", "add", "to put something with one or more things", "첨가하다"),
    ("process", "process", "a set of actions that are done in order to achieve a goal", "과정"),
    ("produce", "produce", "to make something to be sold", "생산하다"),
    ("harm", "harm", "to make something worse", "해치다"),
    ("room", "room", "the amount of space that a thing needs", "자리, 공간"),
]
BY_SLUG = {s: (w, d) for w, s, d, k in WORDS}
WORD_BY_KR = {k: w for w, s, d, k in WORDS}
SLUG_BY_DEF = {d: s for w, s, d, k in WORDS}

audio_status = {}
errors = []
checks = []


def ok(name, cond, extra=""):
    checks.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(extra)) if not cond else ""))
    if not cond:
        errors.append(name)


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)

    class Quiet(handler.func):
        allow_reuse_address = True

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, "http://127.0.0.1:%d/index.html" % httpd.server_address[1]


def option_texts(page):
    return page.eval_on_selector_all(
        ".opt", 'els => els.map(e => e.querySelector("span:last-child").textContent.trim())')


def audio_states(page):
    return page.evaluate("""() => (window.__audios || []).map(a => ({
        src: (a.currentSrc || a.src || '').split('/').pop(), paused: a.paused,
        t: a.currentTime, err: a.error ? a.error.code : null}))""")


def audio_of(page, slug):
    for st in audio_states(page):
        if st["src"] == slug:
            return st
    return None


def playing(page, slug):
    st = audio_status.get(slug)
    a = audio_of(page, slug)
    good = (st in (200, 206) and a is not None and a["paused"] is False and a["t"] > 0 and not a["err"])
    return good, (st, a)


def btn_label(page, locator):
    return locator.inner_text().replace("🔊", "").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--url", default=None)
    args = ap.parse_args()

    httpd = None
    url = args.url or LIVE
    if args.local:
        httpd, url = serve()

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale="ko-KR")
        page = ctx.new_page()
        console = []
        page.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console.append("pageerror: " + str(e)))

        def on_response(r):
            if "/audio/" in r.url:
                audio_status[r.url.rsplit("/audio/", 1)[-1]] = r.status

        page.on("response", on_response)
        page.add_init_script("""(() => {
            const Orig = window.Audio;
            window.__audios = [];
            window.Audio = function(src){ const a = new Orig(src); window.__audios.push(a); return a; };
        })()""")

        page.goto(url, wait_until="load")
        page.wait_for_selector(".modes")
        print("URL:", url)

        # ── 1. word list ──────────────────────────────────────────────
        page.click('button.mode[data-mode="cards"]')
        page.wait_for_selector(".wcard")
        ok("단어장 카드 12개", page.locator(".wcard").count() == 12, page.locator(".wcard").count())
        defs = page.locator(".wcard button.defplay")
        ok("영영풀이 버튼 12개", defs.count() == 12, defs.count())
        ok("영영풀이 버튼마다 🔊 아이콘", page.locator(".wcard button.defplay .spk").count() == 12)
        ok("영영풀이 버튼 라벨", "발음 듣기" in (defs.first.get_attribute("aria-label") or ""),
           defs.first.get_attribute("aria-label"))
        for i, (word, slug, definition, _kr) in enumerate(WORDS):
            ok("카드 %d 문장 유지 (%s)" % (i + 1, word), btn_label(page, defs.nth(i)) == definition,
               btn_label(page, defs.nth(i)))
        page.screenshot(path=os.path.join(ROOT, "def-cards.png"))
        page.screenshot(path=os.path.join(ROOT, "def-cards-full.png"), full_page=True)

        for i, (word, slug, definition, _kr) in enumerate(WORDS):
            defs.nth(i).click()
            page.wait_for_timeout(500)
            good, ev = playing(page, "def-%s.mp3" % slug)
            ok("카드 %d %s → def-%s.mp3 재생" % (i + 1, word, slug), good, ev)
            ok("카드 %d 재생 표시" % (i + 1), "playing" in (defs.nth(i).get_attribute("class") or ""))

        # word audio stops when a definition starts
        page.locator('.wcard [data-act="speak"]').first.click()
        page.wait_for_timeout(400)
        word_audio = audio_of(page, "ingredient.mp3")
        defs.first.click()
        page.wait_for_timeout(400)
        paused_now = (audio_of(page, "ingredient.mp3") or {}).get("paused")
        ok("단어 발음과 겹치지 않음(단어 MP3 정지)",
           paused_now is True and word_audio is not None and word_audio["paused"] is False,
           (word_audio, paused_now))
        ok("재생 표시는 한 버튼에만", page.locator(".wcard button.defplay.playing").count() == 1,
           page.locator(".wcard button.defplay.playing").count())

        # ── 2. spelling test ──────────────────────────────────────────
        page.click('button[data-act="home"]')
        page.click('button.mode[data-mode="spelling"]')
        page.wait_for_selector("#spell")
        kr = page.locator(".krbig").inner_text().strip()
        word = WORD_BY_KR[kr]
        slug = next(s for w, s, d, k in WORDS if w == word)
        def_text = BY_SLUG[slug][1]
        sp_def = page.locator(".qcard button.defplay")
        ok("스펠링 화면 영영풀이 버튼", sp_def.count() == 1, sp_def.count())
        ok("스펠링 영영풀이 문장 일치", btn_label(page, sp_def.first) == def_text,
           (btn_label(page, sp_def.first), def_text))
        page.screenshot(path=os.path.join(ROOT, "def-spelling.png"), full_page=True)
        sp_def.first.click()
        page.wait_for_timeout(500)
        good, ev = playing(page, "def-%s.mp3" % slug)
        ok("스펠링 영영풀이 재생 (%s)" % slug, good, ev)
        ok("영영풀이 탭은 채점하지 않음", page.locator(".fb").count() == 0)
        page.fill("#spell", word)
        page.press("#spell", "Enter")
        page.wait_for_selector(".fb")
        ok("영영풀이 탭 후에도 채점 정상", "✅" in page.locator(".fb").inner_text(),
           page.locator(".fb").inner_text())

        # ── 3. definition quiz ────────────────────────────────────────
        page.click('button[data-act="quit"]')
        page.click('button.mode[data-mode="definition"]')
        page.wait_for_selector(".qcard")
        ok("영영풀이 퀴즈 문장이 버튼", page.locator(".qcard button.defplay").count() == 1)
        all_played = True
        for i in range(12):
            btn = page.locator(".qcard button.defplay").first
            shown = btn_label(page, btn).strip("“”")
            slug_i = SLUG_BY_DEF[shown]
            ok("영영풀이 퀴즈 %d번 인용부호 유지" % (i + 1), "“" in btn.inner_text())
            btn.click()
            page.wait_for_timeout(450)
            good, ev = playing(page, "def-%s.mp3" % slug_i)
            if not good:
                all_played = False
                ok("영영풀이 퀴즈 %d번 문장 재생 (%s)" % (i + 1, slug_i), good, ev)
            texts = option_texts(page)
            page.locator(".opt").nth(texts.index(BY_SLUG[slug_i][0])).click()
            page.wait_for_selector(".fb")
            page.wait_for_timeout(60)
            nb = page.locator("#nextbtn")
            if nb.count():
                nb.click()
                page.wait_for_timeout(90)
        ok("영영풀이 12문제 문장 모두 재생", all_played)
        score = "".join(page.locator(".score").inner_text().split())
        ok("영영풀이 만점", score == "12/12점", score)

        # ── 4. layout, dark mode, console ─────────────────────────────
        page.click('button[data-act="home"]')
        page.click('button.mode[data-mode="cards"]')
        page.wait_for_selector(".wcard")
        for where in ("cards", "wide"):
            if where == "wide":
                page.set_viewport_size({"width": 1024, "height": 900})
                page.wait_for_timeout(150)
                page.screenshot(path=os.path.join(ROOT, "def-cards-wide.png"))
            sw = page.evaluate("document.documentElement.scrollWidth")
            iw = page.evaluate("window.innerWidth")
            ok("가로 넘침 없음 @%s" % where, sw <= iw + 1, (sw, iw))
        page.set_viewport_size({"width": 390, "height": 844})
        page.emulate_media(color_scheme="dark")
        page.wait_for_timeout(150)
        page.screenshot(path=os.path.join(ROOT, "def-cards-dark.png"))
        page.emulate_media(color_scheme="light")

        got = {k: v for k, v in audio_status.items() if k.startswith("def-")}
        ok("def mp3 12개 모두 200/206", len([k for k, v in got.items() if v in (200, 206)]) == 12, got)
        ok("console 에러 0건", len(console) == 0, console)

        b.close()
    if httpd:
        httpd.shutdown()

    failed = [c for c, good in checks if not good]
    print("\n결과: %d/%d 통과" % (len(checks) - len(failed), len(checks)))
    if failed:
        print("실패:", failed)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
