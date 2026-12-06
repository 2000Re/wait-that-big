"""通常動画(横長)の「地図に引き伸ばされている国トップ5」(2026-12-05〜。それまでは12問のクイズ True Size Challenge)。

11/30 に作ったサンプル(世界トップ5)が好評だったので、クイズをやめてこの形にした。毎週、下の RANKINGS を順に回す。
数字はすべて地図データから計算する(手で書いた数字はない):
  引き伸ばされ方 = メルカトル図での本当の場所の見かけの面積 ÷ 同じ形を赤道まで動かしたときの見かけの面積
本体が国全体の97%未満の国(遠くに大きな島や海外領土があるアメリカ・フランスなど)は入れない。

流れ: 導入(何を比べるか)→ 5位から1位まで、国を赤道まで動かして「地図では赤道の何倍に見えるか」→ 終わり(1位と、コメントの呼びかけ)
"""
import json
import random
from datetime import datetime
from pathlib import Path

from PIL import ImageDraw

import catalog as K
import episodes as E
import geo
import media as M

ROOT = Path(__file__).resolve().parent
NOTE = {"Greenland": "(an autonomous territory of Denmark)"}

# (key, 見出し, 題名, 対象の大陸(None なら世界), 何位から)
RANKINGS = [
    ("world", "Top 5 places the world map stretches the most", "The 5 Places Your World Map Stretches the Most", None, 1),
    ("world_next", "Places #6 to #10 the world map stretches the most",
     "Stretched by the Map: Places #6–10 You Didn't Expect", None, 6),
    ("asia", "Top 5 countries in Asia the map stretches the most",
     "Asia's Most Stretched Countries on the World Map (Top 5)", {"Asia"}, 1),
    ("americas", "Top 5 places in the Americas the map stretches the most",
     "The Americas: 5 Places the World Map Stretches the Most", {"North America", "South America"}, 1),
    ("south", "Top 5 southern countries the map stretches the most",
     "It Happens in the South Too: 5 Countries the Map Stretches", "south", 1),
    ("europe", "Top 5 countries in Europe the map stretches the most",
     "Europe's Most Stretched Countries on the World Map (Top 5)", {"Europe"}, 1),
]


def stretch_rows():
    rows = []
    for n in K.C:
        if geo.body_share(n) < 0.97:
            continue
        c = geo.centroid(n)
        rows.append((geo.merc_area(geo.body(n)) / geo.merc_area(geo.moved(n, (c[0], 0))), n, c[1]))
    return sorted(rows, reverse=True)


def ranking_for(number, long_history):
    """この回のランキング。まだ出していないものを RANKINGS の順に。全部出したら最初から(番号で回す)。"""
    done = {h.get("ranking") for h in long_history}
    for r in RANKINGS:
        if r[0] not in done:
            return r
    return RANKINGS[(number - 1) % len(RANKINGS)]


def top5(rank):
    key, _, _, where, start = rank
    rows = stretch_rows()
    if where == "south":
        rows = [r for r in rows if r[2] < 0]
    elif where:
        rows = [r for r in rows if K.continent(r[1]) in where]
    return [(start + i, r, n) for i, (r, n, _) in enumerate(rows[start - 1:start + 4])]


def build(args, L):
    """L は longform(画面の部品・mix・render・投稿)。meta.json まで書く。"""
    L.PANEL_LAYER = L.panel_layer()
    L.CREDIT = L.text(["Map data: Natural Earth (public domain) · Mercator projection · shapes moved at true size"],
                      20, (170, 180, 200, 230), bold=False, width=L.W, shadow=160)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    hp = Path(args.history) if args.history else None
    long_history = json.loads(hp.read_text().strip() or "[]") if hp and hp.exists() else []
    number = max([h["number"] for h in long_history], default=0) + 1
    rank = ranking_for(number, long_history)
    key, heading, title, _, start = rank
    items = top5(rank)
    tts = M.make_tts(args.tts)
    W, H = L.W, L.H
    print(f"#{number}: {key} " + ", ".join(f"{p}. {n} {r:.1f}" for p, r, n in items), flush=True)

    def header(img, sub):
        d = ImageDraw.Draw(img)
        d.text((L.PANEL_W / 2, 64), "STRETCHED BY THE MAP", font=M.font(M.SANS_BOLD, 30), fill=M.GOLD + (255,), anchor="mm")
        d.text((L.PANEL_W / 2, 112), sub, font=M.font(M.SANS_BOLD, 36), fill=M.WHITE + (255,), anchor="mm")

    sub = f"#{start}–{start + 4}" if start > 1 else "TOP 5"

    def intro():
        lines = {"q": f"{heading}.",
                 "how": "Flat maps stretch land near the poles. We'll slide each one down to the equator, at its real "
                        "size, and see how much bigger the map makes it look."}
        clips, dur = M.say_all(tts, lines)
        at = {"q": 0.3}
        at["how"] = at["q"] + dur["q"] + 0.4
        view = L.world_view()
        base = L.base_map(view, equator=True)
        ttl = L.text(L.wrap(heading, 54, L.PANEL_W - 80, max_lines=4), 54, M.WHITE)
        end = max(11.0, at["how"] + dur["how"] + 0.8)

        def frame(t):
            img = base.copy()
            img.alpha_composite(L.PANEL_LAYER)
            header(img, sub)
            img.alpha_composite(M.with_alpha(ttl, M.ease(t / 0.5)), (0, 300))
            img.alpha_composite(L.CREDIT, (0, H - 44))
            return img
        return dict(clips=clips, at=at, effects=[(M.sfx_whoosh(), 0.0)], end=end, frame=frame, chapter="Intro",
                    thumb_t=1.0)

    def segment(pos, r, n):
        short, say = K.short(n), K.spoken(n)
        c = geo.centroid(n)
        dst = (c[0], 0.0)
        a0 = [list(x) for x in geo.body(n)]
        view = geo.View.fit([a0, geo.moved(n, dst)], L.MAP_BOX)
        base = L.base_map(view, hide={n}, equator=True)
        lines = {
            "q": f"Number {pos}: {say}.",
            "move": "Now let's slide it down to the equator.",
            "ans": f"On the map, {say} looks about {E.times(r)} times bigger than it would at the equator.",
        }
        clips, dur = M.say_all(tts, lines)
        at = {"q": 0.3}
        at["move"] = at["q"] + dur["q"] + 0.6
        move = (at["move"] + 0.3, at["move"] + 0.3 + max(3.0, dur["move"] + 0.6))
        at["ans"] = move[1] + 0.2
        end = max(11.0, at["ans"] + dur["ans"] + 2.0)
        big_no = L.text([f"#{pos}"], 120, M.GOLD + (255,))
        name = L.text(L.wrap(short, 56, L.PANEL_W - 80), 56, M.WHITE)
        note = L.text([NOTE[n]], 26, (190, 200, 215, 255), bold=False) if n in NOTE else None
        big = L.wrap(f"Looks {E.times(r)}× bigger on the map", 46, L.PANEL_W - 110)
        small = [f"Real area: {E.fmt_area(geo.area_km2(n))}", "Map size: real place vs equator"]

        def frame(t):
            img = base.copy()
            e = M.ease((t - move[0]) / (move[1] - move[0]))
            if e > 0:
                L.draw_shape(img, view, a0, M.MOVER, alpha=150, outline_only=True)
            L.draw_shape(img, view, geo.moved(n, dst, e) if e > 0 else a0, M.MOVER)
            img.alpha_composite(L.PANEL_LAYER)
            header(img, sub)
            img.alpha_composite(big_no, (0, 200))
            img.alpha_composite(name, (0, 360))
            if note:
                img.alpha_composite(note, (0, 360 + name.height))
            L.answer_box(img, big, small, M.ease((t - at["ans"]) / 0.3), y=620)
            img.alpha_composite(L.CREDIT, (0, H - 44))
            return img
        return dict(clips=clips, at=at, effects=[(M.sfx_pop(), 0.25), (M.sfx_whoosh(), move[0]), (M.sfx_ding(), at["ans"])],
                    end=end, frame=frame, chapter=f"#{pos} {short}", thumb_t=move[0] - 0.2, key=n,
                    answer=f"#{pos} {short}: looks about {E.times(r)}× bigger on the map than at the equator")

    def outro():
        first = items[0][2]
        lines = {"q": f"Number {items[0][0]} is {K.spoken(first)}. Which one surprised you most? Tell me in the comments!"}
        clips, dur = M.say_all(tts, lines)
        view = L.world_view()
        base = L.base_map(view, equator=True)
        txt = L.text(["Which one", "surprised you most?"], 54, M.WHITE)
        end = max(11.0, 0.3 + dur["q"] + 1.5)

        def frame(t):
            img = base.copy()
            img.alpha_composite(L.PANEL_LAYER)
            header(img, sub)
            img.alpha_composite(txt, (0, 380))
            img.alpha_composite(L.CREDIT, (0, H - 44))
            return img
        return dict(clips=clips, at={"q": 0.3}, effects=[], end=end, frame=frame, chapter="Which surprised you?")

    segs = [intro()] + [segment(p, r, n) for p, r, n in reversed(items)] + [outro()]
    m, total = L.mix(segs)
    wav = out / "audio.wav"
    L.write_wav(wav, m)
    starts, t0 = [], 0.0
    for sg in segs:
        starts.append(t0)
        t0 += sg["end"]
    L.check_chapters(starts, total)
    print(f"動画を書き出しています({total:.0f} 秒)", flush=True)
    starts = L.render(out / "video.mp4", wav, segs, total)
    wav.unlink()
    thumb(segs[-2], title, out / "thumbnail.jpg", L)
    desc = [f"{heading}. Flat (Mercator) maps stretch land near the poles, so places far from the equator look much "
            "bigger than they really are. Each one is moved down to the equator at its true size. 🌍", "",
            "Chapters:"]
    desc += [f"{L.stamp(st)} {sg['chapter']}" for sg, st in zip(segs, starts)]
    desc += ["", "The ranking:"] + [sg["answer"] for sg in reversed(segs[1:-1])]
    desc += ["", "How it's measured: the shape's area on the Mercator map at its real place, divided by the same shape's "
             "area on the map after moving it to the equator. Places whose mainland is less than 97% of the whole "
             "(for example the USA with Alaska and Hawaii) are left out. Areas are calculated on the WGS84 ellipsoid.",
             *[f"Note: {x}." for x in dict.fromkeys(E.AREA_NOTES[n] for _, _, n in items if n in E.AREA_NOTES)],
             "Map data: Natural Earth (public domain).", "", f"Daily true-size Shorts: {L.CHANNEL}", f"Website: {L.SITE}/",
             "", "#maps #geography #truesize #mercator"]
    meta = {
        "number": number,
        "ranking": key,
        "keys": [f"rank:{n}" for _, _, n in items],
        "date": datetime.now(L.TZ).date().isoformat(),
        "video": "video.mp4",
        "thumbnail": "thumbnail.jpg",
        "seconds": round(total, 1),
        "title": f"{title} 🌍"[:100],
        "description": L.M_yt("\n".join(desc)),
        "tags": ["true size", "mercator projection", "maps", "geography", "world map", "true size of countries",
                 "map projection", "top 5"],
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    print(f"完了: {out / 'video.mp4'}({total:.0f} 秒)")
    print(meta["description"])


def thumb(seg, title, path, L):
    """サムネイル(1280x720): 1位の場面に、大きな文字。"""
    from PIL import Image
    img = seg["frame"](seg["thumb_t"]).convert("RGBA")
    ImageDraw.Draw(img).rectangle([0, 0, L.PANEL_W, L.H], fill=L.NAVY + (255,))
    words = L.wrap(title.upper(), 70, L.PANEL_W - 60, max_lines=5)
    img.alpha_composite(L.text(words, 70, M.GOLD + (255,), spacing=1.05, shadow=255), (0, 180))
    img.convert("RGB").crop((0, 0, L.W - 96, L.H - 54)).resize((1280, 720), Image.LANCZOS).save(path, quality=90)
