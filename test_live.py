#!/usr/bin/env python3
"""Live functional test against the published GitHub Pages URL (mobile 390x844)."""
import os, threading, http.server, socketserver, functools, json, sys
from playwright.sync_api import sync_playwright, expect

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 0

Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
class Quiet(Handler.func):
    allow_reuse_address = True
    def log_message(self, *a): pass

DATA = {
    'ingredient': ('noun', '재료', 'one of the foods used to make a dish'),
    'vegetarian': ('noun', '채식주의자', 'a person who does not eat meat'),
    'planet': ('noun', '행성', 'a very large round object in space that moves around a star'),
    'farmland': ('noun', '농지', 'a piece of land used to grow crops or raise animals for food'),
    'cut down': ('verb phrase', '(나무를 잘라) 쓰러뜨리다', 'to make a tree fall by cutting it near the bottom'),
    'heart': ('noun', '심장', 'the organ in your chest that pumps blood'),
    'blend': ('verb', '섞다, 혼합하다', 'to fully mix things into a smooth substance'),
    'add': ('verb', '첨가하다', 'to put something with one or more things'),
    'process': ('noun', '과정', 'a set of actions that are done in order to achieve a goal'),
    'produce': ('verb', '생산하다', 'to make something to be sold'),
    'harm': ('verb', '해치다', 'to make something worse'),
    'room': ('noun', '자리, 공간', 'the amount of space that a thing needs'),
}
BY_KR = {v[1]: k for k, v in DATA.items()}
BY_DEF = {v[2]: k for k, v in DATA.items()}

errors = []
checks = []

def ok(name, cond, extra=''):
    checks.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + ((' :: ' + str(extra)) if extra and not cond else ''))
    if not cond:
        errors.append('check:' + name)

def settle(page):
    page.wait_for_timeout(90)

def option_texts(page):
    return page.eval_on_selector_all('.opt', 'els => els.map(e => e.querySelector("span:last-child").textContent.trim())')

def answer_meaning(page, correct=True):
    word = page.locator('.qword').inner_text().strip()
    kr = DATA[word][1]
    texts = option_texts(page)
    if correct:
        idx = texts.index(kr)
    else:
        idx = next(i for i, t in enumerate(texts) if t != kr)
    page.locator('.opt').nth(idx).click()
    page.wait_for_selector('.fb')
    settle(page)
    return word, page.locator('.fb').inner_text()

def answer_definition(page, correct=True):
    d = page.locator('.qdef').first.inner_text().strip().replace('🔊', '').strip().strip('“”"\'')
    word = BY_DEF[d]
    texts = option_texts(page)
    idx = texts.index(word) if correct else next(i for i, t in enumerate(texts) if t != word)
    page.locator('.opt').nth(idx).click()
    page.wait_for_selector('.fb')
    settle(page)
    return word

def answer_spelling(page, typed=None):
    kor = page.locator('.krbig').inner_text().strip()
    word = BY_KR[kor]
    value = typed if typed is not None else word
    inp = page.locator('#spell')
    inp.fill(value)
    inp.press('Enter')
    page.wait_for_selector('.fb')
    settle(page)
    return word, page.locator('.fb').inner_text()

def go_home(page):
    btn = page.locator('[data-act="home"]').first
    if btn.count() > 0:
        btn.click()
    settle(page)

def score_text(page):
    return ''.join(page.locator('.score').inner_text().split())

def next_q(page):
    page.locator('#nextbtn').click()
    settle(page)

def no_hscroll(page, where):
    sw = page.evaluate('document.documentElement.scrollWidth')
    iw = page.evaluate('window.innerWidth')
    ok('no horizontal overflow @' + where, sw <= iw + 1, f'scrollWidth={sw} innerWidth={iw}')

class _Ctx:
    def __enter__(self): return self
    def __exit__(self, *a): return False

with _Ctx():
    URL = 'https://keonnnnnn.github.io/jaea-vocab-quiz/'

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale='ko-KR')
        page = ctx.new_page()
        console_errors = []
        page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: console_errors.append('pageerror: ' + str(e)))
        page.goto(URL, wait_until='load')
        settle(page)

        ok('title', page.title() == '📚 재아 영단어 테스트 · Lesson 11', page.title())
        ok('h1', '재아 영단어 테스트' in page.locator('h1').inner_text())
        ok('lesson label', 'Lesson 11' in page.locator('.eyebrow').inner_text())
        ok('4 mode cards', page.locator('.mode').count() == 4, page.locator('.mode').count())
        ok('speech available', page.evaluate("typeof speechSynthesis !== 'undefined'"))
        no_hscroll(page, 'home')
        page.screenshot(path=os.path.join(ROOT, 'live-home.png'))
        page.screenshot(path=os.path.join(ROOT, 'home-full.png'), full_page=True)

        # ── 1) word cards ─────────────────────────────
        page.locator('.mode').first.click()
        settle(page)
        ok('12 word cards', page.locator('.wcard').count() == 12, page.locator('.wcard').count())
        ok('card word shows', page.locator('.wword').first.inner_text().strip() == 'ingredient')
        ok('syllable shown', 'in · gre · di · ent' == page.locator('.wsyl').first.inner_text().strip())
        ok('pos chip', page.locator('.pos').first.inner_text().strip().lower() == 'noun')
        ok('definition shown', page.locator('.wdef').first.inner_text().replace('🔊','').strip() == DATA['ingredient'][2])
        ok('korean shown', page.locator('.wkr').first.inner_text().strip() == '재료')
        ok('speaker buttons', page.locator('[data-act="speak"]').count() == 12, page.locator('[data-act="speak"]').count())
        page.locator('[data-act="speak"]').first.click()
        settle(page)
        # star toggle + persistence
        star = page.locator('[data-act="star"]').nth(2)
        star.click(); settle(page)
        ok('star on', star.get_attribute('aria-pressed') == 'true', star.get_attribute('aria-pressed'))
        ok('star count', page.locator('#starcount').inner_text().strip() == '외운 단어 1/12', page.locator('#starcount').inner_text())
        ok('star saved', page.evaluate("localStorage.getItem('jvq.v1.star.planet')") == '1')
        star.click(); settle(page)
        ok('star off', star.get_attribute('aria-pressed') == 'false')
        ok('star removed', page.evaluate("localStorage.getItem('jvq.v1.star.planet')") is None)
        page.screenshot(path=os.path.join(ROOT, 'cards-full.png'), full_page=True)

        # ── 2) meaning quiz (all correct) ─────────────
        go_home(page)
        page.locator('.mode').nth(1).click(); settle(page)
        ok('meaning mode title', page.locator('.tname').inner_text().strip() == '뜻 맞히기', page.locator('.tname').inner_text())
        ok('12 questions count', page.locator('.count').inner_text().strip() == '1 / 12', page.locator('.count').inner_text())
        ok('4 options', page.locator('.opt').count() == 4)
        seen = []
        for i in range(12):
            word, fb = answer_meaning(page, correct=True)
            seen.append(word)
            if i == 1:
                page.screenshot(path=os.path.join(ROOT, 'live-quiz.png'))
                page.screenshot(path=os.path.join(ROOT, 'quiz-full.png'), full_page=True)
            if i == 0:
                ok('correct feedback', '✅' in fb and ('정답' in fb or '맞았' in fb or '좋아요' in fb or '완벽' in fb or '멋져' in fb), fb)
            next_q(page)
        ok('meaning result screen', page.locator('.result').count() == 1)
        ok('meaning score 12/12', score_text(page) == '12/12점', page.locator('.score').inner_text())
        ok('all 12 words asked once', len(set(seen)) == 12, seen)
        ok('allgood box', page.locator('.allgood').count() == 1)
        ok('no wrong-only button', page.locator('[data-kind="wrong"]').count() == 0)
        no_hscroll(page, 'result')
        page.wait_for_timeout(900)
        page.screenshot(path=os.path.join(ROOT, 'result-full.png'), full_page=True)

        # same test again from result
        page.locator('[data-kind="all"]').click(); settle(page)
        ok('restart same quiz', page.locator('.qcard').count() == 1 and page.locator('.count').inner_text().strip() == '1 / 12')

        # ── 3) meaning quiz with 1 wrong + retry wrong only ──
        wrong_word = None
        for i in range(12):
            w, fb = answer_meaning(page, correct=(i != 4))
            if i == 4:
                wrong_word = w
                ok('wrong feedback shows answer', '정답은' in fb, fb)
                ok('feedback red', page.locator('.fb.no').count() == 1)
            next_q(page)
        ok('score 11/12', score_text(page) == '11/12점', page.locator('.score').inner_text())
        ok('wrong list 1', page.locator('.wrow2').count() == 1, page.locator('.wrow2').count())
        ok('wrong list word', page.locator('.wrow2 b').first.inner_text().strip() == wrong_word, page.locator('.wrow2 b').first.inner_text())
        ok('retry-wrong button text', '틀린 단어만 다시 풀기' in page.locator('[data-kind="wrong"]').inner_text())
        page.wait_for_timeout(900)
        page.screenshot(path=os.path.join(ROOT, 'result-wrong.png'), full_page=True)
        page.locator('[data-kind="wrong"]').click(); settle(page)
        ok('wrong-only quiz is 1 question', page.locator('.count').inner_text().strip() == '1 / 1', page.locator('.count').inner_text())
        # answer it correctly this time
        word = page.locator('.qword').inner_text().strip()
        texts = option_texts(page)
        page.locator('.opt').nth(texts.index(DATA[word][1])).click(); page.wait_for_selector('.fb'); settle(page)
        next_q(page)
        ok('wrong-only result 1/1', score_text(page) == '1/1점', page.locator('.score').inner_text())
        # start-over from a wrong-only run still gives the whole 12
        page.locator('[data-kind="all"]').click(); settle(page)
        ok('start over returns full pool', page.locator('.count').inner_text().strip() == '1 / 12', page.locator('.count').inner_text())
        page.locator('[data-act="quit"]').click(); settle(page)

        # ── 4) spelling test ──────────────────────────
        go_home(page)
        page.locator('.mode').nth(2).click(); settle(page)
        ok('spelling mode title', '스펠링' in page.locator('.tname').inner_text())
        sp_word = BY_KR[page.locator('.krbig').inner_text().strip()]
        ok('spelling slots match letter count', page.locator('.slot').count() == len(sp_word), (page.locator('.slot').count(), sp_word))
        ok('first letter hint', page.locator('.slot.first').inner_text().strip() != '')
        page.screenshot(path=os.path.join(ROOT, 'spelling-full.png'), full_page=True)
        handled_cut = False
        wrong_done = False
        casing_done = False
        for i in range(12):
            kor = page.locator('.krbig').inner_text().strip()
            w = BY_KR[kor]
            if w == 'cut down':
                typed = 'cutdown'; handled_cut = True
            elif w == 'harm':
                typed = 'harn'; wrong_done = True
            else:
                typed = w
            if not casing_done and w != 'harm':
                typed = '  ' + typed.upper() + ' '
                casing_done = True
            _, fb = answer_spelling(page, typed)
            if w == 'cut down':
                ok('cut down without space accepted', '✅' in fb, fb)
            if typed.strip().lower() == 'harn':
                ok('spelling wrong detected', '정답은' in fb, fb)
                ok('correct spelling revealed', 'harm' in fb, fb)
            if typed.strip().lower() == w.upper().lower() and typed != w:
                ok('case/space tolerant spelling', '✅' in fb, fb)
            next_q(page)
        ok('cut down was in spelling test', handled_cut)
        ok('harm seen in spelling test', wrong_done)
        ok('spelling score 11/12', score_text(page) == '11/12점', score_text(page))
        ok('spelling wrong list 1', page.locator('.wrow2').count() == 1, page.locator('.wrow2').count())

        # ── 5) definition quiz ────────────────────────
        go_home(page)
        page.locator('.mode').nth(3).click(); settle(page)
        ok('definition mode title', '영영풀이' in page.locator('.tname').inner_text())
        ok('definition prompt', page.locator('.qdef').count() == 1)
        page.screenshot(path=os.path.join(ROOT, 'definition-full.png'), full_page=True)
        for i in range(12):
            answer_definition(page, correct=True)
            next_q(page)
        ok('definition score 12/12', score_text(page) == '12/12점', page.locator('.score').inner_text())

        # ── 6) quit mid-test ──────────────────────────
        go_home(page)
        page.locator('.mode').nth(1).click(); settle(page)
        answer_meaning(page, correct=True)
        next_q(page)
        answer_meaning(page, correct=True)
        page.locator('[data-act="quit"]').click(); settle(page)
        ok('quit returns home', page.locator('.mode').count() == 4)

        # ── 7) dark mode + wide viewport ──────────────
        page.emulate_media(color_scheme='dark')
        go_home(page)
        page.screenshot(path=os.path.join(ROOT, 'dark-home.png'))
        page.locator('.mode').first.click(); settle(page)
        no_hscroll(page, 'cards dark')
        page.emulate_media(color_scheme='light')
        page.set_viewport_size({'width': 1024, 'height': 800})
        go_home(page)
        ok('wide two-column modes', page.evaluate("getComputedStyle(document.querySelector('.modes')).gridTemplateColumns.split(' ').length") == 2)
        page.screenshot(path=os.path.join(ROOT, 'wide-home.png'))
        page.set_viewport_size({'width': 390, 'height': 844})

        # ── console ───────────────────────────────────
        ok('console errors 0', len(console_errors) == 0, console_errors)
        ok('no JS page errors', not any(e.startswith('pageerror') for e in console_errors), console_errors)

        b.close()

print('\n=== %d checks, %d failed ===' % (len(checks), len(errors)))
for e in errors:
    print('FAILED:', e)
sys.exit(1 if errors else 0)
