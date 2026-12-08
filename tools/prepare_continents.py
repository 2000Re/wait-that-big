"""大陸の形と面積を data/continents.geojson に入れる(2026-12-08〜)。

視聴者のリクエスト「How many Greenlands fit Africa?」のため。今はアフリカだけ。
元データは data/countries.geojson(Natural Earth 1:50m Admin 0、パブリックドメイン)。
CONTINENT が Africa の国・地域の形を1つにまとめる。面積は、その国・地域の面積(geo.area_km2 と同じ計算)の合計。
マダガスカルなどの島も入る(地図の「本体」に入るかは geo.body が決める)。

使い方: python tools/prepare_continents.py
"""
import json
import sys
from pathlib import Path

from shapely.geometry import mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import geo  # noqa: E402

OUT = ROOT / "data" / "continents.geojson"
CONTINENTS = ["Africa"]


def rnd(c):
    return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 4), round(c[1], 4)]


def main():
    feats = []
    for cont in CONTINENTS:
        members = [f for f in geo.FEATS if f["properties"].get("CONTINENT") == cont]
        geom = unary_union([shape(f["geometry"]).buffer(0) for f in members]).buffer(0.01).buffer(-0.01)
        area = sum(geo.area_km2(f["properties"]["NAME"]) for f in members)
        g = mapping(geom)
        feats.append({"type": "Feature", "properties": {
            "NAME": cont, "KIND": "continent", "CONTINENT": cont, "LAND_KM2": round(area),
            "MEMBERS": sorted(f["properties"]["NAME"] for f in members)},
            "geometry": {"type": g["type"], "coordinates": rnd(g["coordinates"])}})
        print(f"{cont}: {len(members)} の国・地域、{area:,.0f} km²")
    OUT.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False) + "\n")
    print(f"→ {OUT}")


if __name__ == "__main__":
    main()
