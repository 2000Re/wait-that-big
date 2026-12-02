"""アメリカの50州の形と陸地の面積を data/states.geojson に入れる(2026-12-02〜)。

元データ:
- 形: Natural Earth 1:50m Admin 1 – States, Provinces(パブリックドメイン)
  https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_50m_admin_1_states_provinces.geojson
  五大湖などの湖の上まで州の形に含まれているので、Natural Earth 1:50m Lakes(パブリックドメイン)を切り抜く
  https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_50m_lakes.geojson
- 面積: アメリカ国勢調査局「State Area Measurements and Internal Point Coordinates」(2010)の陸地の面積(Land Area, Sq. Km.)
  https://www.census.gov/geographies/reference-files/2010/geo/state-area.html (このページを保存した HTML を渡す)

使い方: python tools/prepare_states.py <admin_1 の geojson> <lakes の geojson> <国勢調査局のページの HTML>

入れない州:
- 湖を切り抜いた形の面積が、国勢調査局の陸地の面積と5%より大きくずれる州(海の入り江が形に入っているなど)
- Georgia(同じ名前の国がある)
ワシントン D.C. は州ではないので入れない。
"""
import html
import json
import re
import sys
from pathlib import Path

from pyproj import Geod
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

OUT = Path(__file__).resolve().parent.parent / "data" / "states.geojson"
MAX_DIFF = 0.05
SKIP = {"Georgia"}


def rnd(c):
    return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 3), round(c[1], 3)]


def census_land(path):
    """{州の名前: 陸地の面積(km²)}。"""
    out = {}
    for row in re.findall(r"<tr.*?</tr>", Path(path).read_text(), re.S):
        c = [html.unescape(re.sub(r"<.*?>", "", x)).strip() for x in re.findall(r"<t[dh].*?</t[dh]>", row, re.S)]
        if len(c) >= 6 and c[4].replace(",", "").isdigit():
            out[re.sub(r"\d+$", "", c[0])] = int(c[4].replace(",", ""))
    return out


def main(admin1, lakes_path, census_html):
    land = census_land(census_html)
    lakes = unary_union([shape(f["geometry"]).buffer(0) for f in json.loads(Path(lakes_path).read_text())["features"]])
    geod = Geod(ellps="WGS84")
    out, skipped = [], []
    for f in json.loads(Path(admin1).read_text())["features"]:
        p = f["properties"]
        if p.get("adm0_a3") != "USA" or p.get("type_en") != "State" or p["name"] in SKIP:
            continue
        g = shape(f["geometry"]).buffer(0).difference(lakes)
        km2 = abs(geod.geometry_area_perimeter(g)[0]) / 1e6
        diff = km2 / land[p["name"]] - 1
        if abs(diff) > MAX_DIFF:
            skipped.append(f"{p['name']} {diff * 100:+.1f}%")
            continue
        geom = mapping(g)
        out.append({"type": "Feature",
                    "properties": {"NAME": p["name"], "NAME_LONG": p["name"], "CONTINENT": "North America",
                                   "STATE_OF": "United States of America", "LAND_KM2": land[p["name"]],
                                   "NAME_JA": p.get("name_ja"), "NAME_ES": p.get("name_es"), "NAME_FR": p.get("name_fr"),
                                   "NAME_DE": p.get("name_de"), "NAME_PT": p.get("name_pt")},
                    "geometry": {"type": geom["type"], "coordinates": rnd(geom["coordinates"])}})
    out.sort(key=lambda f: f["properties"]["NAME"])
    OUT.write_text(json.dumps({"type": "FeatureCollection", "features": out}, ensure_ascii=False, separators=(",", ":")))
    print(OUT, OUT.stat().st_size // 1024, "KB,", len(out), "states. 入れなかった州:", ", ".join(skipped) or "なし")


if __name__ == "__main__":
    main(*sys.argv[1:4])
