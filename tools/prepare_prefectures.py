"""日本の都道府県の形と面積を data/prefectures.geojson に入れる(2026-12-05〜)。

元データ:
- 形: Natural Earth 1:10m Admin 1 – States, Provinces(パブリックドメイン)の日本の47都道府県
  https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_10m_admin_1_states_provinces.geojson
- 面積: 国土地理院「全国都道府県市区町村別面積調」(令和8年7月1日時点)の CSV
  https://www.gsi.go.jp/KOKUJYOHO/MENCHO/backnumber/R8_07_mencho.csv

使い方: python tools/prepare_prefectures.py <admin_1 10m の geojson> <面積調の CSV>

入れない都道府県:
- 北海道(国土地理院の面積に北方領土を含み、国境に争いのある地域にかかるため)
- 地図の形の面積が国土地理院の面積と5%より大きくずれるもの(沖縄・鹿児島・和歌山・鳥取。離島の形の粗さなど)
形は本土と近くの島だけにする(遠い島は描かない)。面積は国土地理院の面積(島を含む)
"""
import csv
import io
import json
import sys
import unicodedata
from pathlib import Path

from pyproj import Geod
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

OUT = Path(__file__).resolve().parent.parent / "data" / "prefectures.geojson"
MAX_DIFF = 0.05
NEAR_DEG = 0.25           # 本土からこれ(度)以内の島だけを形に入れる
SKIP = {"北海道"}


def rnd(c):
    return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 4), round(c[1], 4)]


def ascii_name(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def gsi_areas(path):
    out = {}
    for r in csv.reader(io.StringIO(Path(path).read_text(encoding="utf-8-sig"))):
        if len(r) > 4 and r[1] and not r[2] and not r[3] and r[4]:
            try:
                out[r[1]] = float(r[4])
            except ValueError:
                pass
    return out


def main(admin1, csv_path):
    area = gsi_areas(csv_path)
    geod = Geod(ellps="WGS84")
    out, skipped = [], []
    for f in json.loads(Path(admin1).read_text())["features"]:
        p = f["properties"]
        if p.get("adm0_a3") != "JPN" or p["name_ja"] in SKIP:
            if p.get("adm0_a3") == "JPN":
                skipped.append(p["name_ja"])
            continue
        g = shape(f["geometry"]).buffer(0).simplify(0.002)
        km2 = abs(geod.geometry_area_perimeter(g)[0]) / 1e6
        diff = km2 / area[p["name_ja"]] - 1
        if abs(diff) > MAX_DIFF:
            skipped.append(f"{p['name_ja']} {diff * 100:+.1f}%")
            continue
        # 形は本土(いちばん大きい部分)と、その近く(NEAR_DEG 以内)の島だけ。遠い島(東京の伊豆・小笠原など)は地図に散らばるので
        # 描かない。面積は国土地理院の面積(島を含む)のまま
        parts = list(g.geoms) if g.geom_type == "MultiPolygon" else [g]
        main = max(parts, key=lambda q: q.area)
        g = unary_union([q for q in parts if q.distance(main) <= NEAR_DEG])
        geom = mapping(g)
        out.append({"type": "Feature",
                    "properties": {"NAME": ascii_name(p["name"]), "NAME_LONG": ascii_name(p["name"]), "CONTINENT": "Asia",
                                   "STATE_OF": "Japan", "KIND": "prefecture", "LAND_KM2": area[p["name_ja"]],
                                   "NAME_JA": p["name_ja"], "NAME_ES": p.get("name_es"), "NAME_FR": p.get("name_fr"),
                                   "NAME_DE": p.get("name_de"), "NAME_PT": p.get("name_pt")},
                    "geometry": {"type": geom["type"], "coordinates": rnd(geom["coordinates"])}})
    out.sort(key=lambda f: f["properties"]["NAME"])
    OUT.write_text(json.dumps({"type": "FeatureCollection", "features": out}, ensure_ascii=False, separators=(",", ":")))
    print(OUT, OUT.stat().st_size // 1024, "KB,", len(out), "prefectures. 入れなかった:", ", ".join(skipped))


if __name__ == "__main__":
    main(*sys.argv[1:3])
