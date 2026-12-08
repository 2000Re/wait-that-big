"""3つの形式の動画を作る。どれも 1080x1920・30fps、声は Google Text-to-Speech。

各関数は動画(out/video.mp4)を書き、題名や説明に使う情報(dict)を返す。お題が成り立たないときは None を返す。
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from pyproj import Proj
from shapely.affinity import rotate
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

import catalog as K
import geo
import media as M
from media import W, H

TAIL = 0.4          # 最後の読み上げのあとの間(秒)。以前は 1.0(2026-11-21 に短くした。くり返し再生につなげやすく)
MAP_BOX = (40, 470, W - 40, 1390)     # 地図の主役を収める範囲(下は答えの帯のために空ける)
KICKER = "TRUE SIZE · REAL AREA DATA"   # 2026-11-28〜 本当の面積のデータで比べていることを出す(雑な地図の競合と差をつける)
REQUEST_KICKER = "REQUESTED BY VIEWERS"  # コメントのリクエストの回(viewer_requests.py)は、最初からそう見せる
CURRENT = {}                             # 今作っている回(make_short.py が入れる)。header() がリクエストの回か見る
OUTRO = {"compare": "Which pair should we test next?", "fit": "What should we compare next?",
         "overlay": "Which country should we move next?"}


# ---------------------------------------------------------------- 毎回ちがう言い回し(繰り返しの多い動画に見えないように)

LINES = {
    "lock": ["Lock in your answer!", "Got your guess?", "Make your pick!", "Final answer?", "Time to decide!",
             "Pick one, quick!"],
    "outro_compare": ["Which pair should we test next?", "Name two countries for the next one!",
                      "Did the map fool you?", "Were you right? Tell me below!"],
    "outro_fit": ["What should we compare next?", "Did you guess the number?", "Which country should we fill next?",
                  "How close was your guess?"],
    "outro_overlay": ["Which country should we move next?", "Where should we drop it next time?",
                      "Surprised? Tell me in the comments!", "Name a country to move next!"],
    "outro_space": ["What should we compare next?", "Which planet or moon should we try next?",
                    "Did you see that coming?", "Name a moon for the next one!"],
    "why": ["Flat maps stretch everything near the poles.", "Most world maps stretch the land near the poles.",
            "The usual world map makes countries near the poles look huge.",
            "To flatten the Earth, maps have to stretch the poles."],
    "fill": ["Let's fill it up!", "Let's start filling!", "Watch them pile in!", "Let's count them in!"],
    "q_compare": ["{a} or {b}. Which one is bigger?", "Which is bigger: {a} or {b}?", "{a} or {b}? Pick the bigger one!"],
    "q_fit": ["How many {plural} fit inside {big}?", "Guess how many {plural} fit inside {big}!",
              "How many {plural} would it take to fill {big}?"],
    "q_overlay": ["What if we moved {m} to {region}?", "Let's drop {m} on {region}!",
                  "How far would {m} reach in {region}?"],
    "q_shape": ["Which country is this?", "Can you name this country by its shape?", "Whose outline is this?",
                "Guess the country from its shape!"],
    "outro_route": ["Which city should we draw in next? Tell us in the comments!",
                    "Name a city and a country for the next route!", "Did you spot it before the end?",
                    "Which country should we draw next? Tell me below!"],
    "outro_shape": ["Which shape should we try next?", "Did you get it from the shape alone?",
                    "Was it easy or hard? Tell me below!", "Name a country for the next shape quiz!"],
    "q_space_area": ["Which is bigger: all of {a}'s surface, or {b}?", "{b}, or the whole surface of {a}? Which is bigger?",
                     "Could {b} cover all of {a}? Which is bigger?"],
    "outro_space_area": ["Which planet or country should we compare next?", "Did you see that coming?",
                         "Name a moon and a country for the next one!", "Were you right? Tell me below!"],
    "q_space": ["{a} or {b}. Which one is wider?", "Which is wider: {a} or {b}?", "{a} or {b}? Pick the wider one!"],
}


def vary(c, key, **kw):
    """番号で言い回しを回す(同じ番号なら作り直しても同じ)。役ごとに周期をずらす。"""
    if key.startswith("outro_") and c.get("teaser"):
        return c["teaser"]["outro"]              # 予告編の回(make_short.teaser_plan): 通常動画へ誘う
    opts = LINES[key]
    n = c.get("number", 1) + sum(map(ord, key))
    t = opts[n % len(opts)].format(**kw)
    if key.startswith("q_") and c.get("requested"):
        t = "A viewer asked for this one! " + t        # 視聴者のリクエストの回(viewer_requests.py)
    return t[:1].upper() + t[1:]


# 面積の数え方の注記(2026-11-29〜)。デンマークの面積は本土だけ(グリーンランド・フェロー諸島を除く。
# Natural Earth でも別の地域)。「グリーンランドもデンマークの一部だから間違い」というコメントがあったので、明記する
AREA_NOTES = {"Denmark": "Denmark = mainland Denmark only (not counting Greenland or the Faroe Islands)"}
# アメリカの州は陸地の面積(湖や海の水面を含めない)。ミシガン州などは水面を含めると面積が大きく変わる
# カシミールの国境(2026-12-03〜)。地図(Natural Earth)は実際に治めている範囲で引いてあり、インドの公式の地図
# (パキスタン・中国が治める地域もインドに含む)と違う。「Indian map is wrong」というコメントが来たので、
# インド・パキスタン・中国が出る回に注記を出す(どちらが正しいとは言わない)
KASHMIR_NOTE = "Borders shown as currently administered (Natural Earth); parts of Kashmir are disputed"
AREA_NOTES.update({n: KASHMIR_NOTE for n in ("India", "Pakistan", "China")})
# クリミア(2026-12-06〜)。地図(Natural Earth)ではロシアの中に描かれ、面積もロシアに入っているが、国際的にはウクライナの一部とされている
# (国連総会決議 68/262)。ロシア・ウクライナが出る回に注記を出す
CRIMEA_NOTE = "Map data (Natural Earth) shows Crimea with Russia; it is internationally recognized as part of Ukraine"
AREA_NOTES.update({n: CRIMEA_NOTE for n in ("Russia", "Ukraine")})
# イレミ三角地帯(2026-12-08〜)。地図(Natural Earth)はケニアに含めていて、ケニアの面積が公式の 580,367 km² より約2%大きく出る
# (#47 に「ケニアの面積を計算して」というコメント)。ケニア・南スーダンが出る回に注記を出す(どちらが正しいとは言わない)
ILEMI_NOTE = ("Map data (Natural Earth) includes the Ilemi Triangle, an area disputed between Kenya and South Sudan, "
              "in Kenya")
AREA_NOTES.update({n: ILEMI_NOTE for n in ("Kenya", "S. Sudan")})
# 大陸(2026-12-08〜)。面積は地図データの国・地域の合計
AREA_NOTES.update({n: f"{n} = all {n}n countries and territories in the map data (Natural Earth), including islands"
                   for n in K.CONTINENTS})
AREA_NOTES.update({n: f"{n} = land area only (U.S. Census Bureau), not counting lakes or coastal waters"
                   for n in K.STATES if n not in K.PREFECTURES})
AREA_NOTES.update({n: "Prefecture areas: Geospatial Information Authority of Japan (July 2026)" for n in K.PREFECTURES})
NOTE = ""            # 今の回の注記(make_short.py が入れる)。画面の下の出典の行の上に出す
NOTE_SHIFT = 28


def note_lines():
    """注記を1つずつ別の行に(2つ重なると1行に収まらないため)。"""
    return NOTE.split(" · ") if NOTE else []


def credit_lines(text):
    return note_lines() + [text]


def place_name(ne_name):
    """画面に出す国名と、読み上げる国名。"""
    if ne_name in K.C:
        return K.short(ne_name), K.spoken(ne_name)
    long = geo.feature(ne_name)["properties"].get("NAME_LONG") or ne_name
    the = long.startswith(("United ", "Republic", "Central African", "Dominican", "Czech", "Democratic", "Gambia",
                           "Bahamas", "Solomon", "Maldives", "Comoros", "Marshall", "Faroe"))
    return long, ("the " if the else "") + long


TITLE_Y = 150


def header(title, kicker=KICKER):
    """(上の小見出し, 題名, 選択肢の y, 残り時間バーの y)。題名が2行なら、選択肢をその分下げる。"""
    lines, fnt = M.fit_lines(title, M.SANS_BOLD, W - 120, [64, 58, 54, 50])
    tl = M.text_layer(lines, fnt, M.WHITE, spacing=1.1)
    pill_y = max(262, TITLE_Y + tl.height - 2)
    if CURRENT.get("requested"):
        kicker = REQUEST_KICKER
    return M.text_layer([kicker], M.font(M.SANS_BOLD, 30), M.GOLD), tl, pill_y, pill_y + 112


def times(r):
    """1.83 → '1.8'、7.4 → '7'。"""
    return f"{r:.1f}" if r < 3 else f"{round(r)}"


# ---------------------------------------------------------------- どっちが大きい？


def compare(c, tts, out, rng):
    a, b = c["a"], c["b"]
    sa, sb = K.short(a), K.short(b)
    va, vb = K.spoken(a), K.spoken(b)
    area_a, area_b = geo.area_km2(a), geo.area_km2(b)
    r = area_b / area_a
    app = geo.merc_area(geo.body(a)) / geo.merc_area(geo.body(b))
    src, dst = geo.centroid(a), geo.centroid(b)
    a0 = [list(x) for x in geo.body(a)]
    a1 = geo.moved(a, dst)
    view = geo.View.fit([a0, geo.body(b), a1], MAP_BOX)
    base = M.base_map(view, colors={b: M.TARGET}, hide={a}, equator=True)

    lines = {
        "q": vary(c, "q_compare", a=va, b=vb),
        "look": f"On this map, {va} looks bigger." if app >= 1.25 else "On this map, they look about the same.",
        "lock": vary(c, "lock"),
        "move": f"Now let's move {va} onto {vb}.",
        "ans": f"{K.cap(vb)} is about {times(r)} times bigger!",
        "why": vary(c, "why"),
        "outro": vary(c, "outro_compare"),
    }
    clips, dur = M.say_all(tts, lines)
    at = {"q": 0.08}
    at["look"] = at["q"] + dur["q"] + 0.3
    at["lock"] = at["look"] + dur["look"] + 0.3
    reveal = at["lock"] + dur["lock"] + 1.8
    at["move"] = reveal
    move = (reveal + 0.3, reveal + 0.3 + max(3.0, dur["move"] + 0.6))
    at["ans"] = move[1] + 0.2
    at["why"] = at["ans"] + dur["ans"] + 0.35
    at["outro"] = at["why"] + dur["why"] + 0.4
    end = at["outro"] + dur["outro"] + TAIL
    effects = [(M.sfx_whoosh(), 0.0), *M.countdown_ticks(reveal), (M.sfx_whoosh(), move[0]), (M.sfx_ding(), at["ans"])]
    wav = out / "audio.wav"
    M.write_audio(wav, end, clips, at, effects)

    kicker, qmain, pill_y, timer_y = header("Which one is bigger?")
    pills = [M.pill(sa, M.MOVER, w=460, dot=True), M.pill(sb, M.TARGET, w=460, dot=True)]
    right = M.pill(sb, M.TARGET, w=460, glow=True, dot=True)
    big_lines, big_font = M.fit_lines(f"{sb} is {times(r)}× bigger!", M.SANS_BOLD, W - 160, [66, 58, 50])
    big = M.text_layer(big_lines, big_font, M.GOLD + (255,), shadow=230)
    stats = M.text_layer([f"{sb}  {fmt_area(area_b)}", f"{sa}  {fmt_area(area_a)}"], M.font(M.SANS_BOLD, 36),
                         (235, 235, 235, 255), shadow=220)
    credit = M.text_layer(credit_lines(M.CREDIT), M.font(M.SANS, 22), (170, 180, 200, 230), shadow=160)
    band_h = 110 + 70 * len(big_lines)

    def frame(t):
        img = base.copy()
        e = M.ease((t - move[0]) / (move[1] - move[0]))
        if e > 0:
            M.draw_shape(img, view, a0, M.MOVER, alpha=160, outline_only=True)    # もとの位置に輪郭を残す
        M.draw_shape(img, view, geo.moved(a, dst, e) if e > 0 else a0, M.MOVER)
        img.alpha_composite(kicker, (0, 110))
        img.alpha_composite(qmain, (0, TITLE_Y))
        rr = M.ease((t - at["ans"]) / 0.3)
        for k, pl in enumerate(pills):
            px = 60 + k * 500
            if k == 1 and rr > 0:
                img.alpha_composite(M.with_alpha(pl, 1 - rr), (px, pill_y))
                img.alpha_composite(M.with_alpha(right, rr), (px, pill_y))
            else:
                img.alpha_composite(M.with_alpha(pl, 1 - 0.6 * rr), (px, pill_y))
        M.timer_bar(img, t, 0.0, reveal, y=timer_y)
        if rr > 0:
            M.band(img, 1420, 1420 + band_h + 60, rr)
            img.alpha_composite(M.with_alpha(big, rr), (0, 1430))
            if t >= at["why"]:
                img.alpha_composite(M.with_alpha(stats, M.ease((t - at["why"]) / 0.4)), (0, 1430 + 70 * len(big_lines) + 30))
        img.alpha_composite(credit, (0, 1850 - NOTE_SHIFT * len(note_lines())))
        return img

    M.render(out / "video.mp4", wav, end, frame)
    M.save_thumb(frame(reveal - 0.6), out / "site.jpg")
    return dict(
        site=dict(question=f"{sa} or {sb}: which is bigger?", choices=[sa, sb], answer=1,
                  result=f"{sb} is about {times(r)}× bigger!",
                  details=[f"{sb}: {fmt_area(area_b)}", f"{sa}: {fmt_area(area_a)}"]),
        title=f"{sa} or {sb}: which is bigger? 🌍",
        title_vals=dict(a=sa, b=sb),
        question=f"{sa} or {sb} — which one is bigger?",
        answer=f"{sb} is about {times(r)}× bigger ({fmt_area(area_b)} vs {fmt_area(area_a)}).",
        countries=[a, b], tags=[sa, sb], seconds=end, lines=lines)


def fmt_area(km2):
    if km2 < 20_000:                       # 小さい面積(都道府県・小さな国)は百の位まで(2,199.94 → 2,200)
        return f"{round(km2, -2):,.0f} km²"
    return f"{km2 / 1e6:.2f} million km²" if km2 >= 1e6 else f"{km2 / 1e3:,.0f},000 km²"


# ---------------------------------------------------------------- 何個入る？


def _pack(view, inside, small, n):
    """small の形(その場所での本当の大きさ)を、inside(画面座標の多角形)の中に、重なりとはみ出しが少ない位置と向きで n 個置く。"""
    minx, miny, maxx, maxy = inside.bounds
    step = max(18.0, math.sqrt(inside.area / 600))
    cands = []
    y = miny + step / 2
    while y < maxy:
        x = minx + step / 2
        while x < maxx:
            if inside.contains(Polygon([(x - 1, y - 1), (x + 1, y - 1), (x + 1, y + 1), (x - 1, y + 1)])):
                cands.append((x, y))
            x += step
        y += step
    src = geo.centroid(small)
    rings = geo.compact_body(small)          # 何個入るかは面積(本体全体)で数え、並べる形は本島のまとまりだけ
    cache = {}
    placed, union = [], None
    many = n > 40                            # 数が多いときは、重なりを近くの形とだけ比べて速くする
    shapes, angles = [], (range(0, 180, 30) if not many else (0, 60, 120))
    for _ in range(n):
        best = None
        for (x, y) in cands:
            if (x, y) not in cache:
                m = geo.mover(src, view.lonlat(x, y))
                ps = [Polygon(view.pts(m(r))).buffer(0) for r in rings]
                ps = [g for p in ps for g in (p.geoms if hasattr(p, "geoms") else [p]) if g.area > 60]
                full = MultiPolygon(ps)
                cache[(x, y)] = (full, full.simplify(3))
            full, simp = cache[(x, y)]
            for ang in angles:
                g = rotate(simp, ang, origin=(x, y))
                if many:
                    near = [q for q in tree.query(g)] if shapes else []
                    over = sum(g.intersection(shapes[i]).area for i in near)
                else:
                    over = g.intersection(union).area if union is not None else 0.0
                cost = g.difference(inside).area + 1.5 * over
                if best is None or cost < best[0]:
                    best = (cost, (x, y), ang)
        _, xy, ang = best
        g = rotate(cache[xy][0], ang, origin=xy)
        placed.append([list(p.exterior.coords) for p in g.geoms])
        sg = rotate(cache[xy][1], ang, origin=xy)
        if many:
            shapes.append(sg)
            tree = STRtree(shapes)
        else:
            union = sg if union is None else unary_union([union, sg])
    return placed


def fit_choices(n, rng):
    shapes = [(0.5, 1, 1.8), (0.3, 0.6, 1), (1, 1.7, 2.8), (0.55, 1, 1.6)]
    for _ in range(20):
        f = rng.choice(shapes)
        vals = sorted({max(2, round(n * x)) for x in f})
        if len(vals) == 3 and n in vals:
            return [str(v) for v in vals], vals.index(n)
    return [str(max(2, n // 2)), str(n), str(n * 2)], 1


def fit(c, tts, out, rng):
    big, small = c["big"], c["small"]
    sb, ss, plural = K.short(big), K.short(small), K.info(small)[2]
    vb = K.spoken(big)
    area_b, area_s = geo.area_km2(big), geo.area_km2(small)
    n = round(area_b / area_s)
    choices, correct = fit_choices(n, rng)
    view = geo.View.fit([geo.body(big)], MAP_BOX, pad=0.05)
    base = M.base_map(view, colors={big: M.TARGET})
    main = max(geo.body(big), key=geo.ring_area_km2)
    inside = Polygon(view.pts(main)).buffer(0)
    copies = _pack(view, inside, small, n)

    lines = {
        "q": vary(c, "q_fit", plural=plural, big=vb),
        "c": f"Is it {choices[0]}? {choices[1]}? Or {choices[2]}?",
        "lock": vary(c, "lock"),
        "fill": vary(c, "fill"),
        "ans": f"About {n} {plural}!",
        "outro": vary(c, "outro_fit"),
    }
    clips, dur = M.say_all(tts, lines)
    at = {"q": 0.08}
    at["c"] = at["q"] + dur["q"] + 0.25
    at["lock"] = at["c"] + dur["c"] + 0.3
    reveal = at["lock"] + dur["lock"] + 1.8
    at["fill"] = reveal + 0.1
    t_fill0 = at["fill"] + dur["fill"] + 0.1
    step = min(0.28, 5.0 / max(1, len(copies)))
    at["ans"] = t_fill0 + step * len(copies) + 0.3
    at["outro"] = at["ans"] + dur["ans"] + 0.6
    end = at["outro"] + dur["outro"] + TAIL
    effects = [(M.sfx_whoosh(), 0.0), *M.countdown_ticks(reveal), (M.sfx_ding(), at["ans"])]
    every = max(1, math.ceil(len(copies) / 40))     # 数が多いときは、ポンの音を40回くらいまでに間引く
    effects += [(M.sfx_pop(), t_fill0 + k * step) for k in range(0, len(copies), every)]
    wav = out / "audio.wav"
    M.write_audio(wav, end, clips, at, effects)

    kicker, qmain, pill_y, timer_y = header(f"How many {plural} fit inside {sb}?")
    pills = [M.pill(ch, (200, 200, 210), w=220) for ch in choices]
    right = M.pill(choices[correct], (200, 200, 210), w=220, glow=True)
    f_count = M.font(M.SANS_BOLD, 120)
    ans_txt, ans_size = f"About {n} {plural}!", 70
    while ans_size > 44 and M.font(M.SANS_BOLD, ans_size).getlength(ans_txt) > W - 180:   # 長い国名でも画面に収める
        ans_size -= 2
    big_txt = M.text_layer([ans_txt], M.font(M.SANS_BOLD, ans_size), M.GOLD + (255,), shadow=230)
    note = M.text_layer([f"by area: {sb} {fmt_area(area_b)} ÷ {ss} {fmt_area(area_s)}"], M.font(M.SANS, 28),
                        (220, 225, 235, 255), shadow=200)
    credit = M.text_layer(credit_lines(M.CREDIT), M.font(M.SANS, 22), (170, 180, 200, 230), shadow=160)
    centers = [(sum(x for p in cp for x, _ in p) / sum(len(p) for p in cp),
                sum(y for p in cp for _, y in p) / sum(len(p) for p in cp)) for cp in copies]

    def frame(t):
        img = base.copy()
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        shown = 0
        for k, cp in enumerate(copies):
            tk = t_fill0 + k * step
            if t < tk:
                continue
            shown += 1
            s = 1.3 - 0.3 * M.ease((t - tk) / 0.18)          # 少し大きく現れて、もとの大きさに
            cx, cy = centers[k]
            col = M.MOVER if k % 2 == 0 else (255, 196, 90)
            for poly in cp:
                d.polygon([(cx + (x - cx) * s, cy + (y - cy) * s) for x, y in poly], fill=col + (235,),
                          outline=(70, 30, 10, 255), width=2)
        img.alpha_composite(layer)
        img.alpha_composite(kicker, (0, 110))
        img.alpha_composite(qmain, (0, TITLE_Y))
        rr = M.ease((t - at["ans"]) / 0.3)
        for k, pl in enumerate(pills):
            px = 90 + k * 310
            if k == correct and rr > 0:
                img.alpha_composite(M.with_alpha(pl, 1 - rr), (px, pill_y))
                img.alpha_composite(M.with_alpha(right, rr), (px, pill_y))
            else:
                img.alpha_composite(M.with_alpha(pl, 1 - 0.6 * rr), (px, pill_y))
        M.timer_bar(img, t, 0.0, reveal, y=timer_y)
        if shown and t < at["ans"] + 0.3:
            ImageDraw.Draw(img).text((W / 2, 1520), f"× {shown}", font=f_count, fill=M.MOVER + (255,), anchor="mm",
                                     stroke_width=6, stroke_fill=(10, 14, 24, 255))
        if rr > 0:
            M.band(img, 1430, 1610, rr)
            img.alpha_composite(M.with_alpha(big_txt, rr), (0, 1440))
            img.alpha_composite(M.with_alpha(note, rr), (0, 1545))
        img.alpha_composite(credit, (0, 1850 - NOTE_SHIFT * len(note_lines())))
        return img

    M.render(out / "video.mp4", wav, end, frame)
    M.save_thumb(frame(reveal - 0.6), out / "site.jpg")
    return dict(
        site=dict(question=f"How many {plural} fit inside {sb}?", choices=choices, answer=correct,
                  result=f"About {n} {plural}!",
                  details=[f"{sb}: {fmt_area(area_b)}", f"{ss}: {fmt_area(area_s)}",
                           f"{fmt_area(area_b)} ÷ {fmt_area(area_s)} ≈ {n}"]),
        title=f"How many {plural} fit in {sb}? 🌍",
        title_vals=dict(plural=plural, big=sb, small=ss),
        question=f"How many {plural} fit inside {sb}?",
        answer=f"About {n} (by area: {sb} {fmt_area(area_b)} ÷ {ss} {fmt_area(area_s)}).",
        countries=[big, small], tags=[sb, ss], seconds=end, lines=lines)


# ---------------------------------------------------------------- 重ねてみる


def overlay_spot(c, rng):
    """行き先の地域の中で、日本などの両端がどちらも陸(しかも別々の国)に届く置き場所を探す。"""
    m = c["mover"]
    cx, cy = c["center"]
    found = []
    for dx in range(-8, 9, 2):
        for dy in range(-8, 9, 2):
            dst = (cx + dx, cy + dy)
            mv = geo.mover(geo.centroid(m), dst)
            p, q, km = geo.farthest_pair([mv(r) for r in geo.compact_body(m)])   # 端は本島のまとまりで測る(小さな離島は見えないので)
            (na, la), (nb, lb) = geo.country_at(*p), geo.country_at(*q)
            if la and lb and na != nb and m not in (na, nb):
                famous = (na in K.C) + (nb in K.C)
                found.append((-famous, abs(dx) + abs(dy), rng.random(), dst, p, q, km, na, nb))
    if not found:
        return None
    found.sort()
    return found[0][3:]


def overlay(c, tts, out, rng):
    m = c["mover"]
    sm, vm = K.short(m), K.spoken(m)
    spot = overlay_spot(c, rng)
    if spot is None:
        return None
    dst, p, q, km_exact, na, nb = spot
    if p[1] < q[1]:
        p, q, na, nb = q, p, nb, na                     # p = 北の端
    (sa, va), (sbn, vb) = place_name(na), place_name(nb)
    km = int(round(km_exact / 100) * 100)
    src = geo.centroid(m)
    final = geo.moved(m, dst)
    view = geo.View.fit([final], MAP_BOX, pad=0.2)
    base = M.base_map(view, hide={m})
    base_hi = M.base_map(view, colors={na: M.TARGET, nb: M.TARGET}, hide={m})
    # 最初の一枚から、飛んでくる形が画面の端に見えているように、動きの途中から始める
    frac0 = 0.0
    for i in range(100):
        f = i / 100
        xs = [x for r in geo.moved(m, dst, f) for x, y in view.pts(r) if M.SHADE_TOP < y < H]
        if xs and min(xs) < W - 60 and max(xs) > 60:
            frac0 = min(0.9, f + 0.09)
            break

    lines = {
        "q": vary(c, "q_overlay", m=vm, region=c["region_say"]),
        "land": f"{K.cap(vm)} would stretch from {va}...",
        "land2": f"all the way to {vb}!",
        "km": f"That's about {km:,} kilometers.",
        "outro": vary(c, "outro_overlay"),
    }
    clips, dur = M.say_all(tts, lines)
    fly1 = 2.6
    at = {"q": 0.1}
    at["land"] = max(fly1 + 0.4, at["q"] + dur["q"] + 0.3)
    at["land2"] = at["land"] + dur["land"] + 0.1
    at["km"] = at["land2"] + dur["land2"] + 0.4
    at["outro"] = at["km"] + dur["km"] + 0.7
    end = at["outro"] + dur["outro"] + TAIL
    effects = [(M.sfx_whoosh(), 0.0), (M.sfx_pop(), fly1), (M.sfx_pop(), at["land"] + 0.1),
               (M.sfx_pop(), at["land2"] + 0.1), (M.sfx_ding(), at["km"])]
    wav = out / "audio.wav"
    M.write_audio(wav, end, clips, at, effects)

    region_title = c["region"][:1].upper() + c["region"][1:] if not c["region"].startswith("the ") else c["region"]
    kicker, title, _, _ = header(f"What if {sm} were in {region_title}?")
    f_lab, f_km = M.font(M.SANS_BOLD, 44), M.font(M.SANS_BOLD, 64)
    credit = M.text_layer(credit_lines(M.CREDIT + " · same size on the globe"), M.font(M.SANS, 22), (170, 180, 200, 230), shadow=160)
    pa, pb = view.xy(*p), view.xy(*q)

    def label(d, xy, text, r, above):
        x, y = xy
        d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=(255, 255, 255, int(255 * r)), outline=(10, 14, 24, 255), width=3)
        bw = d.textlength(text, font=f_lab) / 2 + 22
        tx = min(W - 20 - bw, max(20 + bw, x))
        ty = y - 52 if above else y + 52
        d.rounded_rectangle([tx - bw, ty - 34, tx + bw, ty + 34], radius=18, fill=(8, 12, 24, int(225 * r)))
        d.text((tx, ty), text, font=f_lab, fill=(255, 255, 255, int(255 * r)), anchor="mm")

    def frame(t):
        u = M.ease(t / fly1)
        hi = M.ease((t - at["land"]) / 0.4)
        img = Image.blend(base, base_hi, 0.75 * hi) if hi > 0 else base.copy()
        M.draw_shape(img, view, geo.moved(m, dst, frac0 + (1 - frac0) * u), M.MOVER, alpha=225)
        img.alpha_composite(kicker, (0, 110))
        img.alpha_composite(title, (0, TITLE_Y))
        d = ImageDraw.Draw(img)
        ra, rb, rk = (M.ease((t - at[k]) / 0.25) for k in ("land", "land2", "km"))
        if rk > 0:
            for k in range(0, 40, 2):
                s0, s1 = k / 40, min(1.0, (k + 1) / 40)
                if s0 > rk:
                    break
                s1 = min(s1, rk)
                d.line([pa[0] + (pb[0] - pa[0]) * s0, pa[1] + (pb[1] - pa[1]) * s0,
                        pa[0] + (pb[0] - pa[0]) * s1, pa[1] + (pb[1] - pa[1]) * s1], fill=(255, 255, 255, 255), width=6)
        if ra > 0:
            label(d, pa, sa, ra, above=True)
        if rb > 0:
            label(d, pb, sbn, rb, above=False)
        if rk > 0:
            M.band(img, 1725, 1835, rk, x0=170, x1=W - 170)
            ImageDraw.Draw(img).text((W / 2, 1780), f"≈ {km:,} km", font=f_km, fill=M.GOLD + (int(255 * rk),), anchor="mm")
        img.alpha_composite(credit, (0, 1862 - NOTE_SHIFT * len(note_lines())))
        return img

    M.render(out / "video.mp4", wav, end, frame)
    M.save_thumb(frame(at["km"] + 0.6), out / "site.jpg")
    return dict(
        site=dict(question=f"What if {sm} were in {region_title}?", choices=[], answer=None,
                  result=f"{sm} would stretch from {sa} to {sbn}.",
                  details=[f"About {km:,} km from end to end"]),
        title=f"What if {sm} were in {region_title}? 🌍",
        title_vals=dict(m=sm, region=region_title),
        question=f"What if {sm} were in {region_title}?",
        answer=f"It would stretch from {sa} to {sbn} — about {km:,} km.",
        # 端の2国も記録して、次の回から避ける(例: 「Iran to Libya」のあとに Iran や Libya の回が続かないように)
        countries=list(dict.fromkeys([m, na, nb])), tags=[sm, c["region"].replace("the ", "")], seconds=end, lines=lines)


# ---------------------------------------------------------------- 宇宙(天体の直径と国の幅)


def starfield(seed):
    rng = np.random.default_rng(seed)
    img = Image.new("RGBA", (W, H), (5, 7, 16, 255))
    d = ImageDraw.Draw(img)
    for _ in range(420):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.choice([0.6, 0.9, 1.3, 1.8], p=[0.55, 0.25, 0.15, 0.05])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(220, 225, 255, int(rng.uniform(90, 255))))
    return img


def body_disk(diam_px, color, seed):
    """手続きで描く天体(色のついた円盤・まだら・クレーター・縁の暗さ)。写真ではないので、形と大きさを見せるためのもの。"""
    s = int(diam_px) + 4
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    c = (s - 1) / 2
    r = np.hypot(xx - c, yy - c) / (diam_px / 2)
    base = np.zeros((s, s), np.float32)
    for _ in range(5):                                     # 大きなまだら
        cx, cy, rad = rng.uniform(0.2, 0.8) * s, rng.uniform(0.2, 0.8) * s, rng.uniform(0.12, 0.25) * s
        base -= 0.07 * np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * rad ** 2)))
    for _ in range(70):                                    # クレーター(左上から光)
        cx, cy = rng.uniform(0, s), rng.uniform(0, s)
        rad = rng.uniform(0.006, 0.035) * s * (1 if rng.random() < 0.92 else 2.0)
        dd = np.hypot(xx - cx, yy - cy) / rad
        lx, ly = (xx - cx) / rad, (yy - cy) / rad
        base += np.exp(-((dd - 1) ** 2) / 0.03) * (0.035 + 0.035 * np.clip(lx + ly, -1, 1))
        base += np.exp(-(dd ** 2) / 0.5) * (-0.04 - 0.03 * np.clip(-(lx + ly), -1, 1))
    grain = np.kron(rng.normal(0, 1, (s // 4 + 1, s // 4 + 1)), np.ones((4, 4)))[:s, :s].astype(np.float32)
    base += 0.035 * grain
    shade = np.sqrt(np.clip(1 - r ** 2, 0, 1)) ** 0.35
    v = np.clip(1 + base, 0.3, 1.3) * (0.55 + 0.45 * shade)
    rgb = np.clip(np.stack([v * color[0], v * color[1], v * color[2]], -1), 0, 255).astype(np.uint8)
    alpha = (np.clip((1 - r) * diam_px / 2 + 0.5, 0, 1) * 255).astype(np.uint8)
    img = Image.fromarray(np.dstack([rgb, alpha]), "RGBA")
    out = Image.new("RGBA", (s + 80, s + 80), (0, 0, 0, 0))
    ImageDraw.Draw(out).ellipse([40, 40, s + 40, s + 40], fill=color + (60,))
    out = out.filter(ImageFilter.GaussianBlur(18))
    out.alpha_composite(img, (40, 40))
    return out


def round_km(x):
    return int(round(x / 10) * 10) if x < 1000 else int(round(x / 100) * 100)


def space(c, tts, out, rng):
    b, n = c["body"], c["country"]
    bsay, desc, diam, color = K.BODIES[b]
    bs = b.replace("The ", "the ") if b.startswith("The ") else b
    bs_label = b.replace("The ", "") if b == "The Moon" else b
    cs, csay = K.short(n), K.spoken(n)
    width, height = K.country_width(n)
    bk, ck = round_km(diam), round_km(width)
    if bk == ck:
        bk, ck = int(round(diam / 10) * 10), int(round(width / 10) * 10)
    body_wins = diam > width
    # 国の形(正距方位図法、km)。本土の東西の中心と、全体の南北の中心を原点にする
    cen = geo.centroid(n)
    P = Proj(f"+proj=aeqd +lat_0={cen[1]} +lon_0={cen[0]} +units=km")
    rings = [[P(lo, la) for lo, la in r] for r in geo.body(n)]
    main = max(geo.body(n), key=geo.ring_area_km2)
    mx = [P(lo, la)[0] for lo, la in main]
    ys = [y for r in rings for _, y in r]
    xs_all = [x for r in rings for x, _ in r]
    ox, oy = (max(mx) + min(mx)) / 2, (max(ys) + min(ys)) / 2
    rings = [[(x - ox, y - oy) for x, y in r] for r in rings]
    full_w, full_h = max(xs_all) - min(xs_all), max(ys) - min(ys)
    k = min(560 / diam, 980 / max(width, full_w), 500 / full_h)   # 1 km あたりの画素(天体と国で同じ)
    R = diam * k / 2
    body_c = (W / 2, 470 + 120 + R)                 # 上に天体の札の分を空ける
    ctry_c0 = (W / 2, max(body_c[1] + R + 90 + full_h * k / 2 + 50, 1420))

    lines = {
        "q": vary(c, "q_space", a=bs, b=csay),
        "lock": vary(c, "lock"),
        "move": f"Let's put {csay} on {bs}.",
        "ans": f"{K.cap(bs if body_wins else csay)} is wider!",
        "nums": f"{K.cap(bs)}, {desc}, is about {bk:,} kilometers across. {K.cap(csay)} is about {ck:,} kilometers wide.",
        "outro": vary(c, "outro_space"),
    }
    clips, dur = M.say_all(tts, lines)
    at = {"q": 0.08}
    at["lock"] = at["q"] + dur["q"] + 0.4
    reveal = at["lock"] + dur["lock"] + 1.8
    at["move"] = reveal + 0.1
    move = (at["move"] + dur["move"] * 0.5, at["move"] + dur["move"] + 0.9)
    at["ans"] = move[1] + 0.2
    at["nums"] = at["ans"] + dur["ans"] + 0.4
    at["outro"] = at["nums"] + dur["nums"] + 0.6
    end = at["outro"] + dur["outro"] + TAIL
    effects = [(M.sfx_whoosh(), 0.0), *M.countdown_ticks(reveal), (M.sfx_whoosh(), move[0]),
               (M.sfx_ding(), at["ans"]), (M.sfx_pop(), at["nums"])]
    wav = out / "audio.wav"
    M.write_audio(wav, end, clips, at, effects)

    bg = starfield(rng.randrange(1 << 30))
    disk = body_disk(2 * R, color, rng.randrange(1 << 30))
    kicker, title, pill_y, timer_y = header("Which one is wider?", kicker="TRUE SIZE · SPACE")
    pills = [M.pill(bs_label, color, w=460, dot=True), M.pill(cs, M.MOVER, w=460, dot=True)]
    win = 0 if body_wins else 1
    right = M.pill([bs_label, cs][win], [color, M.MOVER][win], w=460, glow=True, dot=True)
    f_lab, f_sub = M.font(M.SANS_BOLD, 40), M.font(M.SANS, 26)
    credit = M.text_layer(credit_lines("Sizes: NASA · Map: Natural Earth (public domain) · same scale"), M.font(M.SANS, 22),
                          (170, 180, 200, 230), shadow=160)

    def measure(d, cx, y, km_, col, a, label):
        half = km_ * k / 2
        ca = col + (int(255 * a),)
        d.line([cx - half, y, cx + half, y], fill=ca, width=5)
        for x in (cx - half, cx + half):
            d.line([x, y - 16, x, y + 16], fill=ca, width=5)
        tw = d.textlength(label, font=f_lab) / 2 + 18
        d.rounded_rectangle([cx - tw, y - 64, cx + tw, y - 14], radius=14, fill=(8, 12, 24, int(220 * a)))
        d.text((cx, y - 39), label, font=f_lab, fill=(255, 255, 255, int(255 * a)), anchor="mm")

    def tag(d, x, y, name, sub=None):
        tw = max(d.textlength(name, font=f_lab), d.textlength(sub or "", font=f_sub)) / 2 + 18
        hgt = 52 if not sub else 84
        d.rounded_rectangle([x - tw, y - 26, x + tw, y - 26 + hgt], radius=14, fill=(8, 12, 24, 210))
        d.text((x, y), name, font=f_lab, fill=(255, 255, 255, 255), anchor="mm")
        if sub:
            d.text((x, y + 34), sub, font=f_sub, fill=(200, 205, 220, 255), anchor="mm")

    def frame(t):
        img = bg.copy()
        img.alpha_composite(disk, (int(body_c[0] - disk.width / 2), int(body_c[1] - disk.height / 2)))
        u = M.ease((t - move[0]) / (move[1] - move[0]))
        cx = ctry_c0[0] + (body_c[0] - ctry_c0[0]) * u
        cy = ctry_c0[1] + (body_c[1] - ctry_c0[1]) * u
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for r in rings:
            d.polygon([(cx + x * k, cy - y * k) for x, y in r], fill=M.MOVER + (int(255 - 70 * u),),
                      outline=(255, 230, 200, 255), width=3)
        img.alpha_composite(layer)
        d = ImageDraw.Draw(img)
        if u == 0:
            tag(d, body_c[0], body_c[1] - R - 74, bs_label, desc)
            tag(d, ctry_c0[0], ctry_c0[1] - full_h * k / 2 - 45, cs)
        rn = M.ease((t - at["nums"]) / 0.4)
        if rn > 0:
            y0 = max(body_c[1] + R, body_c[1] + full_h * k / 2) + 110
            measure(d, body_c[0], y0, diam, color, rn, f"{bs_label}  {bk:,} km")
            measure(d, body_c[0], y0 + 120, width, M.MOVER, rn, f"{cs}  {ck:,} km")
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle([0, 0, W, M.SHADE_TOP], fill=(5, 7, 16, 225))
        img.alpha_composite(sh)
        img.alpha_composite(kicker, (0, 110))
        img.alpha_composite(title, (0, TITLE_Y))
        rr = M.ease((t - at["ans"]) / 0.3)
        for i, pl in enumerate(pills):
            px = 60 + i * 500
            if i == win and rr > 0:
                img.alpha_composite(M.with_alpha(pl, 1 - rr), (px, pill_y))
                img.alpha_composite(M.with_alpha(right, rr), (px, pill_y))
            else:
                img.alpha_composite(M.with_alpha(pl, 1 - 0.6 * rr), (px, pill_y))
        M.timer_bar(img, t, 0.0, reveal, y=timer_y)
        img.alpha_composite(credit, (0, 1860 - NOTE_SHIFT * len(note_lines())))
        return img

    M.render(out / "video.mp4", wav, end, frame)
    M.save_thumb(frame(reveal - 0.6), out / "site.jpg")
    winner = bs_label if body_wins else cs
    return dict(
        site=dict(question=f"{bs_label} or {cs}: which is wider?", choices=[bs_label, cs], answer=win,
                  result=f"{K.cap(winner)} is wider!",
                  details=[f"{bs_label} ({desc}): about {bk:,} km across",
                           f"{cs}: about {ck:,} km wide (east to west, mainland)"]),
        title=f"{bs_label} or {cs}: which is wider? 🌍",
        title_vals=dict(body=bs_label, country=cs, body_say=bs),
        question=f"{bs_label} or {cs} — which one is wider?",
        answer=f"{K.cap(winner)} is wider: {bs_label} is about {bk:,} km across, {cs} about {ck:,} km wide.",
        countries=[n], tags=[bs_label, cs, "space", "solar system"], seconds=end, lines=lines)


# ---------------------------------------------------------------- 形当て(シルエットから国を当てる)


def shape(c, tts, out, rng):
    n = c["country"]
    cs, csay = K.short(n), K.spoken(n)
    choices, correct = K.shape_choices(n, rng)
    twin = K.similar_size(n)
    area = geo.area_km2(n)
    rings = [list(r) for r in geo.body(n)]
    # シルエット: 正距方位図法(km)で本当の形のまま、画面の中央に大きく
    cen = geo.centroid(n)
    P = Proj(f"+proj=aeqd +lat_0={cen[1]} +lon_0={cen[0]} +units=km")
    km = [[P(lo, la) for lo, la in r] for r in rings]
    xs = [x for r in km for x, _ in r]
    ys = [y for r in km for _, y in r]
    k = min(880 / (max(xs) - min(xs)), 820 / (max(ys) - min(ys)))
    ox, oy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    sil = [[(W / 2 + (x - ox) * k, 930 - (y - oy) * k) for x, y in r] for r in km]
    # 答え: 地図の上の本当の位置(まわりの国も見えるように広めに)
    view = geo.View.fit([rings], MAP_BOX, pad=0.28)
    onmap = [view.pts(r) for r in rings]
    base = M.base_map(view, hide={n})
    blank = Image.new("RGBA", (W, H), M.SEA + (255,))
    bd = ImageDraw.Draw(blank)
    for gx in range(0, W, 90):
        bd.line([gx, M.SHADE_TOP, gx, H], fill=M.GRID + (255,))
    for gy in range(M.SHADE_TOP, H, 90):
        bd.line([0, gy, W, gy], fill=M.GRID + (255,))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([0, 0, W, M.SHADE_TOP], fill=(8, 12, 24, 235))
    blank.alpha_composite(sh)

    say = [x[:1].upper() + x[1:] for x in choices]
    fact = (f"{K.cap(csay)} is about the same size as {K.spoken(twin)}." if twin
            else f"{K.cap(csay)} covers about {fmt_area(area).replace('km²', 'square kilometers')}.")
    lines = {
        "q": vary(c, "q_shape"),
        "c": f"Is it {say[0]}? {say[1]}? Or {say[2]}?",
        "lock": vary(c, "lock"),
        "ans": f"It's {csay}!",
        "fact": fact,
        "outro": vary(c, "outro_shape"),
    }
    clips, dur = M.say_all(tts, lines)
    at = {"q": 0.08}
    at["c"] = at["q"] + dur["q"] + 0.25
    at["lock"] = at["c"] + dur["c"] + 0.3
    reveal = at["lock"] + dur["lock"] + 1.8
    morph = (reveal + 0.1, reveal + 1.5)
    at["ans"] = reveal + 0.2
    at["fact"] = max(morph[1] + 0.2, at["ans"] + dur["ans"] + 0.3)
    at["outro"] = at["fact"] + dur["fact"] + 0.6
    end = at["outro"] + dur["outro"] + TAIL
    effects = [(M.sfx_whoosh(), 0.0), *M.countdown_ticks(reveal), (M.sfx_ding(), at["ans"]), (M.sfx_whoosh(), morph[0])]
    wav = out / "audio.wav"
    M.write_audio(wav, end, clips, at, effects)

    kicker, title, pill_y, timer_y = header("Which country is this?", kicker="SHAPE QUIZ")
    pills = [M.pill(ch, (200, 200, 210), w=320, size=36) for ch in choices]
    right = M.pill(choices[correct], (200, 200, 210), w=320, size=36, glow=True)
    f_lab = M.font(M.SANS_BOLD, 40)
    fact_txt = (f"About the same size as {K.spoken(twin)}" if twin else f"About {fmt_area(area)}")
    fact_l = M.text_layer([fact_txt], M.font(M.SANS_BOLD, 44), M.GOLD + (255,), shadow=230)
    # 比べる国の面積も並べる(どちらの数字か分かるように)
    area_txt = f"{cs}: {fmt_area(area)}" + (f"   ·   {K.short(twin)}: {fmt_area(geo.area_km2(twin))}" if twin else "")
    area_l = M.text_layer([area_txt], M.font(M.SANS, 30), (225, 230, 240, 255), shadow=200)
    credit = M.text_layer(credit_lines(M.CREDIT), M.font(M.SANS, 22), (170, 180, 200, 230), shadow=160)

    def frame(t):
        u = M.ease((t - morph[0]) / (morph[1] - morph[0]))
        img = Image.blend(blank, base, u) if u > 0 else blank.copy()
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        grow = 0.92 + 0.08 * M.ease(t / 3.0)                  # 最初の数秒でゆっくり大きく
        for a, b in zip(sil, onmap):
            pts = []
            for (x0, y0), (x1, y1) in zip(a, b):
                xa, ya = W / 2 + (x0 - W / 2) * grow, 930 + (y0 - 930) * grow
                pts.append((xa + (x1 - xa) * u, ya + (y1 - ya) * u))
            d.polygon(pts, fill=M.MOVER + (240,), outline=(255, 230, 200, 255), width=3)
        if u > 0:
            ImageDraw.Draw(layer).rectangle([0, 0, W, M.SHADE_TOP], fill=(0, 0, 0, 0))
        img.alpha_composite(layer)
        img.alpha_composite(kicker, (0, 110))
        img.alpha_composite(title, (0, TITLE_Y))
        rr = M.ease((t - at["ans"]) / 0.3)
        for i, pl in enumerate(pills):
            px = 20 + i * 345
            a_in = M.ease((t - at["c"] - 0.35 * i) / 0.25)
            if i == correct and rr > 0:
                img.alpha_composite(M.with_alpha(pl, 1 - rr), (px, pill_y))
                img.alpha_composite(M.with_alpha(right, rr), (px, pill_y))
            elif a_in > 0:
                img.alpha_composite(M.with_alpha(pl, a_in * (1 - 0.6 * rr)), (px, pill_y))
        M.timer_bar(img, t, 0.0, reveal, y=timer_y)
        rf = M.ease((t - at["fact"]) / 0.4)
        if rf > 0:
            M.band(img, 1450, 1610, rf)
            img.alpha_composite(M.with_alpha(fact_l, rf), (0, 1462))
            img.alpha_composite(M.with_alpha(area_l, rf), (0, 1540))
        img.alpha_composite(credit, (0, 1850 - NOTE_SHIFT * len(note_lines())))
        return img

    M.render(out / "video.mp4", wav, end, frame)
    M.save_thumb(frame(reveal - 0.6), out / "site.jpg")
    return dict(
        site=dict(question="Which country is this?", choices=choices, answer=correct,
                  result=f"It's {cs}!", details=[f"{cs}: {fmt_area(area)}"] +
                  ([f"About the same size as {K.spoken(twin)} ({fmt_area(geo.area_km2(twin))})"] if twin else [])),
        title=f"Which country has this shape? 🌍",
        title_vals=dict(continent=K.continent(n), area=fmt_area(area)),
        question="Which country is this?",
        answer=f"{cs}." + (f" It's about {fmt_area(area)}, about the same size as {K.spoken(twin)} "
                           f"({fmt_area(geo.area_km2(twin))})." if twin else f" About {fmt_area(area)}."),
        countries=[n], tags=[cs, "shape quiz", "guess the country"], seconds=end, lines=lines)


def _fill_height(r, f):
    """半径 r の円を下から満たして、面積の割合が f になる高さ。"""
    lo, hi = 0.0, 2 * r
    for _ in range(40):
        h = (lo + hi) / 2
        a = r * r * math.acos((r - h) / r) - (r - h) * math.sqrt(max(0.0, 2 * r * h - h * h))
        lo, hi = (h, hi) if a < f * math.pi * r * r else (lo, h)
    return (lo + hi) / 2


def millions(km2):
    return f"{km2 / 1e6:.1f} million"


def space_area(c, tts, out, rng):
    """天体の表面全体の面積と、国の面積を比べる。天体の表面を、面積を変えずに円に広げ(ランベルト正積方位図法で
    球の全体は直径が2倍の円になる)、そこへ同じ縮尺の国を「流し込む」。国が円の何%を埋めるか(あふれるか)で見せる。"""
    b, n = c["body"], c["country"]
    bsay, desc, diam, color = K.BODIES[b]
    bs = b.replace("The ", "the ") if b.startswith("The ") else b
    bs_label = b.replace("The ", "") if b == "The Moon" else b
    cs, csay = K.short(n), K.spoken(n)
    surf, area = K.body_surface_km2(b), K.OFFICIAL_AREA[n]
    f = area / surf
    body_wins = surf > area
    bk = round_km(diam)
    # 国の形(ランベルト正積方位図法、km。面積が正しく見える)
    cen = geo.centroid(n)
    P = Proj(f"+proj=laea +lat_0={cen[1]} +lon_0={cen[0]} +units=km")
    rings = [[P(lo, la) for lo, la in r] for r in geo.body(n)]
    xs = [x for r in rings for x, _ in r]
    ys = [y for r in rings for _, y in r]
    ox, oy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    rings = [[(x - ox, y - oy) for x, y in r] for r in rings]
    full_w, full_h = max(xs) - min(xs), max(ys) - min(ys)
    k = min(820 / (2 * diam), 960 / full_w, 380 / full_h)        # 1 km あたりの画素(天体と国で同じ)
    R = diam * k / 2                     # 球の半径(画素)
    RF = 2 * R                           # 広げた円の半径(面積が球の表面と同じ)
    body_c = (W / 2, 900)                # 広げた円の中心。球もここに描く
    ctry_c0 = (W / 2, min(H - 330, body_c[1] + RF + 60 + full_h * k / 2))
    e = math.sqrt(max(0.0, f - 1))       # あふれた分の円の半径(広げた円の半径に対する割合)
    # 注ぎ終わったら、円(とあふれた分)を同じ倍率で大きく見せる。あふれた分は円の右下の外に置くので、その分も画面に収める
    ZOOM = max(1.0, min(400.0, (W / 2 - 20) / (0.707 * (1 + e) + e + 0.02)) / RF)
    pct = round(f * 100)

    lines = {
        "q": vary(c, "q_space_area", a=bs, b=csay),
        "lock": vary(c, "lock"),
        "move": f"Let's flatten all of {bs}'s surface, and pour {csay} in.",
        "ans": f"{K.cap(bs if body_wins else csay)} is bigger!",
        "nums": (f"{K.cap(bs)}'s whole surface is about {millions(surf)} square kilometers. "
                 f"{K.cap(csay)} is about {millions(area)}. And {bs} is only about {bk:,} kilometers across!"),
        "outro": vary(c, "outro_space_area"),
    }
    clips, dur = M.say_all(tts, lines)
    at = {"q": 0.08}
    at["lock"] = at["q"] + dur["q"] + 0.4
    reveal = at["lock"] + dur["lock"] + 1.8
    at["move"] = reveal + 0.1
    flat = (at["move"] + 0.2, at["move"] + 1.3)                 # 球を円に広げる
    move = (flat[1], flat[1] + 1.0)                              # 国を円の上へ
    pour = (move[1] + 0.1, move[1] + 1.5)                        # 国が溶けて、円を下から満たす
    zoom = (pour[1], pour[1] + 0.7)
    at["ans"] = max(zoom[1], at["move"] + dur["move"] + 0.2)
    at["nums"] = at["ans"] + dur["ans"] + 0.4
    at["outro"] = at["nums"] + dur["nums"] + 0.6
    end = at["outro"] + dur["outro"] + TAIL
    effects = [(M.sfx_whoosh(), 0.0), *M.countdown_ticks(reveal), (M.sfx_whoosh(), flat[0]),
               (M.sfx_whoosh(), move[0]), (M.sfx_ding(), at["ans"]), (M.sfx_pop(), at["nums"])]
    wav = out / "audio.wav"
    M.write_audio(wav, end, clips, at, effects)

    bg = starfield(rng.randrange(1 << 30))
    disk = body_disk(2 * R, color, rng.randrange(1 << 30))
    kicker, title, pill_y, timer_y = header("Which one is bigger?", kicker="TRUE SIZE · SPACE")
    pills = [M.pill(bs_label, color, w=460, dot=True), M.pill(cs, M.MOVER, w=460, dot=True)]
    win = 0 if body_wins else 1
    right = M.pill([bs_label, cs][win], [color, M.MOVER][win], w=460, glow=True, dot=True)
    f_lab, f_sub = M.font(M.SANS_BOLD, 40), M.font(M.SANS, 26)
    credit = M.text_layer(credit_lines("Sizes: NASA · Areas: CIA World Factbook · Map: Natural Earth · same scale"),
                          M.font(M.SANS, 22), (170, 180, 200, 230), shadow=160)
    h_fill = _fill_height(RF, min(f, 1.0))
    extra_r = RF * math.sqrt(max(0.0, f - 1))        # あふれた分(面積が同じ円)
    flat_rgb = tuple(int(v * 0.8) for v in color)

    def tag(d, x, y, name, sub=None):
        tw = max(d.textlength(name, font=f_lab), d.textlength(sub or "", font=f_sub)) / 2 + 18
        hgt = 52 if not sub else 84
        d.rounded_rectangle([x - tw, y - 26, x + tw, y - 26 + hgt], radius=14, fill=(8, 12, 24, 210))
        d.text((x, y), name, font=f_lab, fill=(255, 255, 255, 255), anchor="mm")
        if sub:
            d.text((x, y + 34), sub, font=f_sub, fill=(200, 205, 220, 255), anchor="mm")

    def frame(t):
        img = bg.copy()
        uf = M.ease((t - flat[0]) / (flat[1] - flat[0]))
        if uf < 1:                                                       # 球(だんだん消える)
            img.alpha_composite(M.with_alpha(disk, 1 - uf),
                                (int(body_c[0] - disk.width / 2), int(body_c[1] - disk.height / 2)))
        z = 1 + (ZOOM - 1) * M.ease((t - zoom[0]) / (zoom[1] - zoom[0]))
        rf = RF * z
        if uf > 0:                                                       # 広げた円(球から大きくなる)
            rr = (R + (RF - R) * uf) * z
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            d.ellipse([body_c[0] - rr, body_c[1] - rr, body_c[0] + rr, body_c[1] + rr],
                      fill=flat_rgb + (int(235 * uf),), outline=color + (int(255 * uf),), width=4)
            up = M.ease((t - pour[0]) / (pour[1] - pour[0]))
            if up > 0:                                                   # 下から満たす
                top = body_c[1] + rf - h_fill * z * up
                mask = Image.new("L", (W, H), 0)
                ImageDraw.Draw(mask).ellipse([body_c[0] - rf, body_c[1] - rf, body_c[0] + rf, body_c[1] + rf], fill=255)
                ImageDraw.Draw(mask).rectangle([0, 0, W, top], fill=0)
                fill = Image.new("RGBA", (W, H), M.MOVER + (230,))
                lay.paste(fill, (0, 0), mask)
                if extra_r > 0:                                          # あふれた分
                    er = extra_r * z * up
                    dd = (rf + extra_r * z + 12) * 0.707
                    ex, ey = body_c[0] + dd, body_c[1] + dd
                    d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=M.MOVER + (230,), outline=(255, 230, 200, 255),
                              width=3)
            img.alpha_composite(lay)
        um = M.ease((t - move[0]) / (move[1] - move[0]))
        up = M.ease((t - pour[0]) / (pour[1] - pour[0]))
        if up < 1:                                                       # 国(円の上へ動き、溶けて消える)
            cx = ctry_c0[0] + (body_c[0] - ctry_c0[0]) * um
            cy = ctry_c0[1] + (body_c[1] - ctry_c0[1]) * um
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            for r in rings:
                d.polygon([(cx + x * k, cy - y * k) for x, y in r], fill=M.MOVER + (int(255 - 70 * um),),
                          outline=(255, 230, 200, 255), width=3)
            img.alpha_composite(M.with_alpha(layer, 1 - up))
        d = ImageDraw.Draw(img)
        if uf == 0:
            tag(d, body_c[0], body_c[1] - R - 74, bs_label, desc)
            tag(d, ctry_c0[0], ctry_c0[1] - full_h * k / 2 - 45, cs)
        elif t < at["ans"]:
            tag(d, body_c[0], body_c[1] - rf - 50, f"All of {bs_label}'s surface, flattened")
        ra = M.ease((t - at["ans"]) / 0.4)
        if ra > 0:
            msg = f"{cs} fills {pct}% of it" if f < 1 else f"{cs} is {pct - 100}% bigger than all of it"
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            tag(ImageDraw.Draw(lay), body_c[0], body_c[1] - rf - 50, msg)
            img.alpha_composite(M.with_alpha(lay, ra))
        rn = M.ease((t - at["nums"]) / 0.4)
        if rn > 0:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            dl = ImageDraw.Draw(lay)
            y0 = body_c[1] + rf + 80
            if extra_r:                                                  # あふれた分の円の下へ
                y0 = max(y0, body_c[1] + (rf + extra_r * z + 12) * 0.707 + extra_r * z + 50)
            y0 = min(y0, H - 230)
            for i, (lab, col) in enumerate(((f"{bs_label}  {millions(surf)} km²", color),
                                            (f"{cs}  {millions(area)} km²", M.MOVER))):
                yy = y0 + i * 66
                tw = dl.textlength(lab, font=f_lab) / 2 + 30
                dl.rounded_rectangle([W / 2 - tw, yy - 28, W / 2 + tw, yy + 28], radius=14, fill=(8, 12, 24, 220))
                dl.ellipse([W / 2 - tw + 10, yy - 8, W / 2 - tw + 26, yy + 8], fill=col + (255,))
                dl.text((W / 2 + 8, yy), lab, font=f_lab, fill=(255, 255, 255, 255), anchor="mm")
            img.alpha_composite(M.with_alpha(lay, rn))
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle([0, 0, W, M.SHADE_TOP], fill=(5, 7, 16, 225))
        img.alpha_composite(sh)
        img.alpha_composite(kicker, (0, 110))
        img.alpha_composite(title, (0, TITLE_Y))
        rr = M.ease((t - at["ans"]) / 0.3)
        for i, pl in enumerate(pills):
            px = 60 + i * 500
            if i == win and rr > 0:
                img.alpha_composite(M.with_alpha(pl, 1 - rr), (px, pill_y))
                img.alpha_composite(M.with_alpha(right, rr), (px, pill_y))
            else:
                img.alpha_composite(M.with_alpha(pl, 1 - 0.6 * rr), (px, pill_y))
        M.timer_bar(img, t, 0.0, reveal, y=timer_y)
        img.alpha_composite(credit, (0, 1860 - NOTE_SHIFT * len(note_lines())))
        return img

    M.render(out / "video.mp4", wav, end, frame)
    M.save_thumb(frame(reveal - 0.6), out / "site.jpg")
    winner = bs_label if body_wins else cs
    return dict(
        site=dict(question=f"{bs_label}'s whole surface or {cs}: which is bigger?", choices=[bs_label, cs], answer=win,
                  result=f"{K.cap(winner)} is bigger!",
                  details=[f"{bs_label} ({desc}): whole surface about {millions(surf)} km² (about {bk:,} km across)",
                           f"{cs}: about {millions(area)} km² (total area)"]),
        title=f"Is {bs_label} bigger than {cs}? 🌍",
        title_vals=dict(body=bs_label, country=cs, body_say=bs),
        question=f"{bs_label}'s whole surface or {cs} — which one is bigger?",
        answer=(f"{K.cap(winner)} is bigger: {bs_label}'s whole surface is about {millions(surf)} km², "
                f"{cs} is about {millions(area)} km² ({cs} {'fills' if f < 1 else 'is'} {pct}% of {bs_label}'s surface)."),
        countries=[n], tags=[bs_label, cs, "space", "solar system", "surface area"], seconds=end, lines=lines)


def route(c, tts, out, rng):
    import sys
    import route_art
    return route_art.render(c, tts, out, rng, sys.modules[__name__])


RENDER = {"compare": compare, "fit": fit, "overlay": overlay, "space": space, "shape": shape, "space_area": space_area,
          "route": route}
