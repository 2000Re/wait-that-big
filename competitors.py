"""似たチャンネル(競合)を YouTube で検索して、一覧を出す(手動で1回動かす。.github/workflows/competitors.yml)。

search.list は1回 100 単位なので、キーワードは QUERIES の数だけ(8つで 800 単位。1日の枠は 10,000)。
見つかった動画のチャンネルごとに、ヒットした数・その動画の再生数・登録者数をまとめて、ジョブの概要(Step Summary)
と標準出力に表に出す。自分たちの4チャンネルも、比べるために表に入れる(★印)。
"""
import json
import os
import urllib.parse
from collections import defaultdict

import youtube_upload as Y

API = "https://www.googleapis.com/youtube/v3"
# (どのチャンネルの競合を探すか, キーワード)
QUERIES = [
    ("Wait, That Big?", "true size of countries"),
    ("Wait, That Big?", "how many countries fit inside"),
    ("Guess From Space", "guess the location satellite"),
    ("Guess From Space", "where on earth is this satellite quiz"),
    ("Painted When?", "guess the year painting"),
    ("Painted When?", "art history quiz"),
    ("Too Close to Tell", "guess the object close up zoom out"),
    ("Too Close to Tell", "mystery object what is it museum"),
]
OURS = {"Wait, That Big?", "Guess From Space", "Painted When?", "Too Close to Tell"}


def get(token, path, **q):
    _, _, body = Y.request(f"{API}/{path}?{urllib.parse.urlencode(q)}", headers={"Authorization": f"Bearer {token}"})
    return json.loads(body)


def main():
    token = Y.connect()
    hits = defaultdict(lambda: {"queries": set(), "videos": {}})
    for group, q in QUERIES:
        res = get(token, "search", part="snippet", q=q, type="video", videoDuration="short", maxResults=25,
                  relevanceLanguage="en", order="relevance")
        for it in res.get("items", []):
            ch = it["snippet"]["channelId"]
            hits[ch]["queries"].add(group)
            hits[ch]["videos"][it["id"]["videoId"]] = it["snippet"]["title"]
    # 動画の再生数(50件ずつ、1単位)
    vids = [v for h in hits.values() for v in h["videos"]]
    views = {}
    for i in range(0, len(vids), 50):
        for it in get(token, "videos", part="statistics", id=",".join(vids[i:i + 50])).get("items", []):
            views[it["id"]] = int(it["statistics"].get("viewCount", 0))
    # チャンネルの名前・登録者数・動画数(50件ずつ、1単位)
    chans = list(hits)
    info = {}
    for i in range(0, len(chans), 50):
        for it in get(token, "channels", part="snippet,statistics", id=",".join(chans[i:i + 50])).get("items", []):
            st = it["statistics"]
            info[it["id"]] = (it["snippet"]["title"], int(st.get("subscriberCount", 0) or 0),
                              int(st.get("videoCount", 0) or 0), it["snippet"].get("publishedAt", "")[:10])
    rows = []
    for ch, h in hits.items():
        name, subs, nvid, since = info.get(ch, ("?", 0, 0, ""))
        top = max(h["videos"], key=lambda v: views.get(v, 0))
        rows.append((", ".join(sorted(h["queries"])), name, subs, nvid, since, len(h["videos"]),
                     max(views.get(v, 0) for v in h["videos"]), h["videos"][top][:60], ch, name in OURS))
    lines = ["# 似たチャンネル(YouTube 検索、Shorts の長さの動画)", "",
             "| 探した対象 | チャンネル | 登録者 | 動画数 | 開設 | ヒット数 | 一番多い再生 | その動画 |",
             "|---|---|---:|---:|---|---:|---:|---|"]
    for r in sorted(rows, key=lambda r: (r[0], -r[2])):
        star = "★ " if r[9] else ""
        lines.append(f"| {r[0]} | {star}[{r[1]}](https://www.youtube.com/channel/{r[8]}) | {r[2]:,} | {r[3]:,} | {r[4]} "
                     f"| {r[5]} | {r[6]:,} | {r[7].replace('|', '/')} |")
    text = "\n".join(lines) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(text)


if __name__ == "__main__":
    main()
