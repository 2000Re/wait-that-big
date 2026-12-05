"""ルートアート(2026-12-05〜、形式 route): 街の本当の道をたどる自転車のルートで、国の形を描く。

「This bike route through Tokyo draws a country. Can you guess which one?」→ 3択 → 線が少しずつ伸びる →
答えで国の形を薄く重ね、ルートの距離と自転車で走る時間を言う。

- 国の形: Natural Earth(data/countries.geojson)のいちばん大きい輪(本土。イギリスはグレートブリテン島)
- ルート: 形の輪郭に沿って ROUTE_POINTS 個の通過点を置き、OSRM(FOSSGIS の routing.openstreetmap.de、自転車)で
  本当に通れる道だけをつなぐ。距離と時間は経路検索の結果をそのまま使う(実際に走ったわけではない)
- 出来の判定: ルートの点と目標の輪郭の平均の離れが形の大きさの MAX_DEV 以下、ルートの長さが輪郭の長さの
  MAX_STRETCH 倍以下。だめなら街の中心を少しずらして試す(PLACE_TRIES 回まで)。それでもだめなら None
- 地図: EOX::Maps の OpenStreetMap 地図(osm_3857)。利用条件は出典の表示だけ(WMTSCapabilities の AccessConstraints)。
  「OpenStreetMap { Data © OpenStreetMap contributors, Rendering © EOX and MapServer }」と画面・説明欄に書く
- 配信元に負荷をかけない: タイルは route_cache/ に保存して同じものは取らない。通信は1本ずつ、MIN_INTERVAL 秒あける。
  経路検索は1回の試しで1回だけ
"""
import json
import math
import os
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw
from shapely.geometry import LineString, Point, Polygon

import catalog as K
import geo
import media as M

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("ROUTE_CACHE") or HERE / "route_cache")
UA = {"User-Agent": "wait-that-big/1.0 (+https://github.com/2000Re/wait-that-big)"}
OSRM = "https://routing.openstreetmap.de/routed-bike/route/v1/driving/"
TILE = "https://tiles.maps.eox.at/wmts/1.0.0/osm_3857/default/g/{z}/{y}/{x}.jpg"
Z = 14
MIN_INTERVAL = 0.3
SIZE_KM = 9.0            # 形の長い方の辺
ROUTE_POINTS = 70
MAX_DEV = 0.02           # 平均の離れ ÷ 形の大きさ
MAX_STRETCH = 2.2        # ルートの長さ ÷ 輪郭の長さ
PLACE_TRIES = 3
OFFSETS_KM = [(0, 0), (-2, 0), (0, 2), (2, 0), (0, -2)]
KICKER = "ROUTE ART · REAL STREETS"
CREDIT = ["Map: OpenStreetMap { Data © OpenStreetMap contributors, Rendering © EOX and MapServer }",
          "Bike route: OSRM (FOSSGIS) · Shape: Natural Earth (public domain)"]
DESCRIPTION_CREDIT = ("Street map: OpenStreetMap { Data © OpenStreetMap contributors "
                      "(https://www.openstreetmap.org/copyright), Rendering © EOX (https://maps.eox.at) and MapServer }. "
                      "Bike route: OSRM via FOSSGIS (https://routing.openstreetmap.de). "
                      "Country shape: Natural Earth (public domain).")
NOTE = ("The route is calculated on real streets with a bike-routing service (OpenStreetMap data). We traced the "
        "outline of the country with waypoints and let the router connect them, so the distance and riding time are "
        "the router's estimates. We didn't actually ride it.")

# 形のはっきりした国(本土の輪がそのまま国の形として分かるもの)。細すぎる国(チリなど)は道で描けないので入れない
COUNTRIES = ["Italy", "France", "Spain", "Australia", "Brazil", "United States of America", "Mexico", "Turkey",
             "Thailand", "Vietnam", "South Africa", "Madagascar", "Sri Lanka", "Iceland", "Ireland", "Germany",
             "Argentina", "Egypt", "United Kingdom", "Mongolia", "Peru", "Kazakhstan", "Norway", "India"]
# 街の中心(経度, 緯度)。道が細かく、9 km の形が収まる広さがある街
CITIES = {
    "Tokyo": (139.712, 35.700), "Paris": (2.340, 48.858), "London": (-0.120, 51.510), "Berlin": (13.390, 52.515),
    "Madrid": (-3.700, 40.425), "Rome": (12.490, 41.895), "Chicago": (-87.700, 41.880), "Houston": (-95.400, 29.760),
    "Los Angeles": (-118.310, 34.050), "Dallas": (-96.800, 32.785), "Phoenix": (-112.070, 33.470),
    "Mexico City": (-99.150, 19.410), "São Paulo": (-46.650, -23.560), "Buenos Aires": (-58.460, -34.610),
    "Jakarta": (106.830, -6.200), "Bangkok": (100.540, 13.750), "Seoul": (127.000, 37.550),
    "Warsaw": (21.010, 52.230), "Toronto": (-79.400, 43.680), "New Delhi": (77.210, 28.620),
}


def candidates():
    out = []
    for n in COUNTRIES:
        if n not in K.C or n in K.SHAPE_EXCLUDE and n != "India":
            continue
        for city in CITIES:
            if CITY_COUNTRY.get(city) == n:      # 街のある国を、その街で描かない(例: ローマでイタリア。街の名前が答えの手がかりになる)
                continue
            out.append(dict(format="route", key=f"route:{n}|{city}", country=n, region=city, score=1.0))
    return out


_last = [0.0]


def _get(url, timeout=60):
    time.sleep(max(0.0, MIN_INTERVAL - (time.time() - _last[0])))
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return r.read()
    finally:
        _last[0] = time.time()


def _tile(x, y):
    f = CACHE / f"osm_{Z}_{x}_{y}.jpg"
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_bytes(_get(TILE.format(z=Z, x=x, y=y)))
    return Image.open(f).convert("RGB")


def _px(lon, lat):
    n = 256 * 2 ** Z
    s = math.sin(math.radians(lat))
    return (lon + 180) / 360 * n, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n


def _outline(country):
    """本土の輪郭を、長い方が SIZE_KM になるよう縮めた km 座標(中心が 0,0)の (輪郭, 等間隔の通過点)。"""
    ring = max(geo.body(country), key=geo.ring_area_km2)
    clat = sum(la for _, la in ring) / len(ring)
    clon = sum(lo for lo, _ in ring) / len(ring)
    km = [((lo - clon) * 111.32 * math.cos(math.radians(clat)), (la - clat) * 110.57) for lo, la in ring]
    ext = list(Polygon(km).buffer(0).simplify(8).exterior.coords)
    xs = [x for x, _ in ext]
    ys = [y for _, y in ext]
    k = SIZE_KM / max(max(xs) - min(xs), max(ys) - min(ys))
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    ext = [((x - mx) * k, (y - my) * k) for x, y in ext]
    line = LineString(ext)
    pts = [line.interpolate(line.length * i / ROUTE_POINTS) for i in range(ROUTE_POINTS)]
    return ext, [(p.x, p.y) for p in pts]


def plan(country, city, log=print):
    """dict(route, target, km, hours, dev, center) か None。街の中心を少しずつずらして、出来のよいルートを探す。"""
    ext, pts = _outline(country)
    perim = LineString(ext + ext[:1]).length
    lon0, lat0 = CITIES[city]
    kx, ky = 111.32 * math.cos(math.radians(lat0)), 110.57
    for dx, dy in OFFSETS_KM[:PLACE_TRIES]:
        c_lon, c_lat = lon0 + dx / kx, lat0 + dy / ky
        to_ll = lambda p: (c_lon + p[0] / kx, c_lat + p[1] / ky)  # noqa: E731
        wp = [to_ll(p) for p in pts] + [to_ll(pts[0])]
        url = OSRM + ";".join(f"{lo:.5f},{la:.5f}" for lo, la in wp) + "?overview=full&geometries=geojson"
        try:
            d = json.loads(_get(url, timeout=90))
            r = d["routes"][0]
        except Exception as e:  # noqa: BLE001
            log(f"  経路検索に失敗: {e}")
            continue
        route = r["geometry"]["coordinates"]
        tl = LineString([((p[0] - c_lon) * kx, (p[1] - c_lat) * ky) for p in [to_ll(q) for q in ext + ext[:1]]])
        dev = sum(tl.distance(Point((lo - c_lon) * kx, (la - c_lat) * ky)) for lo, la in route) / len(route)
        km = r["distance"] / 1000
        log(f"  {city} の中心から ({dx:+},{dy:+}) km: {km:.1f} km、平均の離れ {dev * 1000:.0f} m "
            f"({dev / SIZE_KM * 100:.1f}%)、輪郭の {km / perim:.2f} 倍")
        if dev / SIZE_KM <= MAX_DEV and km / perim <= MAX_STRETCH:
            return dict(route=route, target=[to_ll(p) for p in ext], km=km, hours=r["duration"] / 3600, dev=dev)
    return None


# 街のある国(Natural Earth の名前)。外れの選択肢に入れない(メキシコシティの回に「Mexico」が出ると紛らわしいため。2026-12-05)
CITY_COUNTRY = {
    "Tokyo": "Japan", "Paris": "France", "London": "United Kingdom", "Berlin": "Germany", "Madrid": "Spain",
    "Rome": "Italy", "Chicago": "United States of America", "Houston": "United States of America",
    "Los Angeles": "United States of America", "Dallas": "United States of America", "Phoenix": "United States of America",
    "Mexico City": "Mexico", "São Paulo": "Brazil", "Buenos Aires": "Argentina", "Jakarta": "Indonesia",
    "Bangkok": "Thailand", "Seoul": "South Korea", "Warsaw": "Poland", "Toronto": "Canada", "New Delhi": "India",
}


def choices_for(country, rng, city=None):
    home = CITY_COUNTRY.get(city)
    wrong = rng.sample([n for n in COUNTRIES if n not in (country, home) and n in K.C], 2)
    opts = [country] + wrong
    rng.shuffle(opts)
    return opts, opts.index(country)


def render(c, tts, out, rng, E):
    """episodes の RENDER から呼ぶ。E は episodes(header・credit_lines などを使う)。"""
    country, city = c["country"], c["region"]
    p = plan(country, city)
    if not p:
        return None
    route, target, KM, HRS = p["route"], p["target"], p["km"], p["hours"]
    names, correct = choices_for(country, rng, city)
    labels = [K.short(n) for n in names]
    say = [K.cap(K.spoken(n)) for n in names]
    hrs = round(HRS * 2) / 2
    lines = {
        "q": (f"This bike route through {city} draws a country. Can you guess which one?"
              if not c.get("requested") else
              f"A viewer asked for this one! This bike route through {city} draws a country. Can you guess which one?"),
        "c": f"{say[0]}? {say[1]}? Or {say[2]}?",
        "ans": f"It's {K.spoken(country)}! {KM:.0f} kilometers of real streets. About {hrs:g} hours by bike.",
        "outro": E.vary(c, "outro_route"),
    }
    clips, dur = M.say_all(tts, lines)
    at = {"q": 0.1}
    at["c"] = at["q"] + dur["q"] + 0.2
    d0 = at["c"] + 0.3
    d1 = max(d0 + 10.0, at["c"] + dur["c"] + 1.0)
    reveal = d1 + 0.4
    at["ans"] = reveal + 0.2
    at["outro"] = at["ans"] + dur["ans"] + 0.5
    end = at["outro"] + dur["outro"] + E.TAIL
    fx = [(M.sfx_whoosh(), 0.0)] + [(M.sfx_pop(), d0 + i * 0.5) for i in range(int((d1 - d0 - 3) / 0.5))]
    fx += M.countdown_ticks(d1) + [(M.sfx_ding(), at["ans"])]
    wav = out / "audio.wav"
    M.write_audio(wav, end, clips, at, fx)

    # 地図(ルートと形が収まる範囲)
    W, H = M.W, M.H
    MAP_Y, MAP_H = M.SHADE_TOP, 1110
    P = [_px(*q) for q in route]
    T = [_px(*q) for q in target]
    allp = P + T
    cx = (min(q[0] for q in allp) + max(q[0] for q in allp)) / 2
    cy = (min(q[1] for q in allp) + max(q[1] for q in allp)) / 2
    span = max(max(q[0] for q in allp) - min(q[0] for q in allp),
               (max(q[1] for q in allp) - min(q[1] for q in allp)) * W / MAP_H) * 1.15
    sc = W / span
    mw, mh = span, MAP_H / sc
    x0, y0 = cx - mw / 2, cy - mh / 2
    tx0, ty0, tx1, ty1 = int(x0 // 256), int(y0 // 256), int((x0 + mw) // 256), int((y0 + mh) // 256)
    mos = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            mos.paste(_tile(tx, ty), ((tx - tx0) * 256, (ty - ty0) * 256))
    box = (int(x0 - tx0 * 256), int(y0 - ty0 * 256), int(x0 - tx0 * 256 + mw), int(y0 - ty0 * 256 + mh))
    mapimg = mos.crop(box).resize((W, MAP_H), Image.LANCZOS)
    scr = lambda q: ((q[0] - x0) * sc, (q[1] - y0) * sc + MAP_Y)  # noqa: E731
    S = [scr(q) for q in P]
    TS = [scr(q) for q in T]
    kx = 111.32 * math.cos(math.radians(route[0][1]))
    cum = [0.0]
    for a, b in zip(route, route[1:]):
        cum.append(cum[-1] + math.hypot((b[0] - a[0]) * kx, (b[1] - a[1]) * 110.57))
    TOT = cum[-1]

    base = Image.new("RGBA", (W, H), M.SEA + (255,))
    base.paste(mapimg, (0, MAP_Y))
    kicker, qtitle, pill_y, timer_y = E.header(f"Which country does this {city} bike route draw?", kicker=KICKER)
    pills = [M.pill(lb, (200, 200, 210), w=320, size=36) for lb in labels]
    right = M.pill(labels[correct], (200, 200, 210), w=320, size=36, glow=True)
    ans = M.text_layer([f"{K.cap(K.short(country))}!"], M.font(M.SANS_BOLD, 80), M.GOLD + (255,), shadow=230)
    sub = M.text_layer([f"{KM:.1f} km of real streets · about {hrs:g} h by bike"], M.font(M.SANS, 38),
                       M.WHITE + (255,), shadow=220)
    credit = M.text_layer(E.credit_lines(CREDIT[0]) + CREDIT[1:], M.font(M.SANS, 22), (180, 188, 205, 235), shadow=160)
    fd = M.font(M.SANS_BOLD, 54)

    def frame(t):
        im = base.copy()
        u = M.ease((t - d0) / (d1 - d0))
        dist = u * TOT
        n = next((j for j, v in enumerate(cum) if v >= dist), len(cum) - 1)
        rr = M.ease((t - reveal) / 0.5)
        if rr > 0:                                   # 答え: 国の形を薄く重ねて比べる
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.polygon(TS, fill=M.GOLD + (int(70 * rr),))
            ld.line(TS + TS[:1], fill=M.GOLD + (int(255 * rr),), width=6, joint="curve")
            im.alpha_composite(lay)
        d = ImageDraw.Draw(im)
        if n > 1:
            d.line(S[:n], fill=(40, 60, 230, 255), width=9, joint="curve")
            if rr < 1:
                x, y = S[n - 1]
                d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=(230, 60, 70, 255), outline="white", width=3)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle([0, 0, W, MAP_Y], fill=(8, 12, 24, 240))
        im.alpha_composite(sh)
        im.alpha_composite(kicker, (0, 110))
        im.alpha_composite(qtitle, (0, E.TITLE_Y))
        for i, pl in enumerate(pills):
            a_in = M.ease((t - at["c"] - 0.35 * i) / 0.25)
            px_ = 20 + i * 345
            if i == correct and rr > 0:
                im.alpha_composite(M.with_alpha(right, rr), (px_, pill_y))
            elif a_in > 0:
                im.alpha_composite(M.with_alpha(pl, a_in * (1 - 0.6 * rr)), (px_, pill_y))
        M.timer_bar(im, t, 0.0, reveal, y=timer_y)
        if t >= d0 and rr < 1:
            M.band(im, 1580, 1685, 1 - rr, x0=290, x1=790)
            ImageDraw.Draw(im).text((W / 2, 1633), f"{dist:4.1f} km", font=fd,
                                    fill=(255, 255, 255, int(255 * (1 - rr))), anchor="mm")
        if rr > 0:
            M.band(im, 1560, 1740, rr, x0=70, x1=W - 70)
            im.alpha_composite(M.with_alpha(ans, rr), (0, 1570))
            im.alpha_composite(M.with_alpha(sub, rr), (0, 1670))
        im.alpha_composite(credit, (0, 1850 - 28 * len(E.note_lines())))
        return im

    M.render(out / "video.mp4", wav, end, frame)
    M.save_thumb(frame(reveal + 1.0), out / "site.jpg")
    sc_ = K.short(country)
    return dict(
        site=dict(question=f"Which country does this {city} bike route draw?", choices=labels, answer=correct,
                  result=f"It's {sc_}!", details=[f"{KM:.1f} km of real streets in {city}",
                                                  f"About {hrs:g} hours by bike (router estimate)"]),
        title=f"Which country does this {city} bike route draw? 🚲",
        title_vals=dict(city=city),
        question=f"This bike route through {city} draws a country. Which one: {labels[0]}, {labels[1]} or {labels[2]}?",
        answer=f"{sc_}. The route is {KM:.1f} km of real streets in {city}, about {hrs:g} hours by bike.",
        countries=[country], tags=[sc_, city, "route art", "bike route", "map art"], seconds=end, lines=lines)
