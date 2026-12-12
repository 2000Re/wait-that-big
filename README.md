# Wait, That Big?

YouTube チャンネル **Wait, That Big?**([@wait-that-big](https://www.youtube.com/@wait-that-big))の Shorts を毎日自動で作って投稿する。

ふつうの地図(メルカトル図法)は、極に近い国ほど大きく描かれる。国の形を **地球の上で** 動かして(大きさを保ったまま地図に描き直して)、本当の大きさを見せる。

## 形式

#15 からは7本周期(`catalog.CYCLE`): overlay → fit → compare → overlay → fit → space → shape。重ねてみる(overlay)と
何個入る？(fit)は2回ずつ(2026-11-21 の再生数の平均が overlay 2,237・fit 1,839・compare 1,473・space 1,358・shape 1,302
だったため)。#14 までは compare → fit → overlay → space → shape の順に1回ずつ回していた。

説明欄の終わりには、最新の通常動画「True Size Challenge」へのリンクと、姉妹チャンネル(Painted When?・Guess From Space・Too Close to Tell)
へのリンクを入れる(上級者向け機能でリンクがクリックできるようになったため。2026-11-21 から Too Close to Tell も入れた)。

| 形式 | 内容 | 例 |
|---|---|---|
| `compare` どっちが大きい？ | 地図では同じくらいか大きく見える国を、比べる相手の上へ動かす | Greenland or Brazil |
| `fit` 何個入る？ | 大きい国に、小さい国が面積でいくつ入るかを当てる。答えの数だけ形を並べる | How many Japans fit inside Australia? |
| `space` 宇宙 | 月・惑星・衛星の直径と、国の東西の幅(本土)を比べる。同じ縮尺で並べ、答えで国を天体に重ねる。直径は NASA の公表値(`catalog.py` の `BODIES`)。島国は使わない | Moon or Australia: which is wider? |
| `shape` 形当て | 国のシルエットだけを見せて3択で当てる。外れは同じ大陸で面積が1/3〜3倍の国。答えでシルエットが地図の上の本当の位置に変形して収まり、「別の大陸の、面積がいちばん近い国」と同じくらいと添える。国境に争いのある地域を含む国(インド、中国、パキスタン、ロシア、ウクライナ)は出さない | Which country is this? |
| `overlay` 重ねてみる | 細長い国などを別の地域に重ねて、端から端までどこに届くかを見せる(クイズではない) | What if Japan were in Europe? |

- 数字と国名は、すべて地図データから計算する(手で書いた答えはない)。面積は WGS84 の楕円体の上で計算(pyproj)。
- 主役にする国は `catalog.py` の一覧(よく知られた国)。国境に争いのある国・地域は主役にしない。
- 遠くに海外領土がある国(フランス、アメリカなど)は、描く形と国全体の面積が食い違うので、大きさの回には出さない。
- お題は「まだ出していないもの」の中から、驚きの大きいものを中心に選ぶ。直近4本に出た国・天体・地域は避ける
  (比べる相手、overlay の行き先の地域と「端から端」の2国も含む)。直近20本に2回出た国もしばらく出さない。
  候補の上位40件の中で1つの国は2件まで(グリーンランドのように、どの組み合わせでも得点が高くなる国が出すぎないように)。
- 候補はおよそ compare 118、fit 637、overlay 100(`python -c "import catalog as K; print({f: len(K.CANDIDATES[f]()) for f in K.FORMATS})"`)。

## 題名

毎回ちがう題名にする(`titles.py`)。形式ごとに6〜7の型を、その形式が出た回数で順に回し、過去と同じ題名と、同じ形式の前の回と同じ型は飛ばす。
答え(どちらが大きいか・何個か・どこに届くか)は題名に書かない。例:「Is Norway really bigger than India? 🌍」、
「Fill Australia with Japans: how many does it take? 🌍」、「Drop Chile on Europe: where does it reach? 🌍」。
型は `upload_history.json` の `title_style` に残る(#4 までは記録なし。#1〜#4 は形式ごとの classic の題名)。

## 翻訳(題名と説明)

投稿のときに、日本語・スペイン語・フランス語・ドイツ語・ポルトガル語の題名と説明を YouTube の「翻訳」として一緒に登録する
(`locales.py`。視聴者の言語でその題名が表示される)。#11 から。AI は使わない: 国名は Natural Earth の `NAME_JA` など
(`data/countries.geojson` に入れた)、題名の型と天体・地域の名前は `locales.py` の表。フランス語・ドイツ語・ポルトガル語は
国名に冠詞が付くので「A ou B : …」のような冠詞の要らない形にしている。ポルトガル語の国名は Natural Earth のもの(ポルトガルの表記)。
説明は、その言語の1〜2行のあとに英語の説明(答え・出典)をそのまま続ける。
YouTube が翻訳を受け付けなかったとき(400・403)は、翻訳なしで投稿する(投稿は止めない)。

## ファイル

| ファイル | 役割 |
|---|---|
| `longform.py` | 通常動画(横長)「True Size Challenge」を作り、投稿する(下の「通常動画」) |
| `viewer_requests.py`・`scan_requests.py` | 視聴者のリクエスト(下の「視聴者のリクエスト」) |
| `make_short.py` | 次のお題を選び、動画(`out/video.mp4`)と `out/meta.json` を作る |
| `catalog.py` | 国の一覧、お題の候補、選び方 |
| `episodes.py` | 3つの形式の画面と声 |
| `geo.py` | 国の形・面積、地球の上での移動、メルカトル図法 |
| `media.py` | 文字・ボタン・地図の下地、Google Text-to-Speech、効果音、動画の書き出し |
| `youtube_upload.py` | YouTube へのアップロードと `upload_history.json` への記録(標準ライブラリのみ) |
| `site_gen.py` | サイトの回ごとのページ・一覧・sitemap を `docs/data/episodes.json` から作り直す(標準ライブラリのみ) |
| `posted_today.py` | 定期実行で、今日もう投稿したかを調べる(1日 `MAX_PER_DAY` 本) |
| `get_youtube_refresh_token.py` | リフレッシュトークンの取得(ローカルPCで一度だけ) |
| `data/countries.geojson` | Natural Earth 1:50m の国境(パブリックドメイン)。`tools/prepare_data.py` で作成 |
| `data/states.geojson` | アメリカの州(47州)の形と陸地の面積。`tools/prepare_states.py` で作成 |
| `fonts/` | Liberation Sans(SIL OFL) |
| `branding/` | アイコン・バナー・チャンネルの説明文 |

## 手元で試す

```bash
pip install -r requirements.txt     # ほかに ffmpeg が必要
python make_short.py --tts dummy --format overlay --history /tmp/none.json --out /tmp/wtb
python make_short.py --tts dummy --key "fit:Australia|Japan" --history /tmp/none.json --out /tmp/wtb
```

`--tts google` は環境変数 `GOOGLE_TTS_API_KEY`(Text-to-Speech API のキー)を使う。声は en-US-Chirp3-HD-Charon、1.1倍速。

## 通常動画「True Size Challenge」(`longform.py`、週1本)

横長(1920x1080)の通常動画。12問を、「どっちが大きい？」(compare)と「何個入る？」(fit)を交互に出す(約3分40秒)。

- 流れ: 導入「Welcome to the True Size Challenge! 12 rounds, 5 seconds each. Keep score!」→ 各問(問題を読む →
  5秒のカウントダウン → 国を動かす/形を並べる → 答えと面積)→ 最後に「How many did you get right?」と点数の目安
  (10〜12: Map master / 6〜9: Globe trotter / 0〜5: Mercator fooled you)
- 画面: 左に回の番号・問題・選択肢・カウントダウン・答え、右に地図。地図の計算・国の動かし方・形の並べ方・声は Shorts と同じ部品
- お題: Shorts と過去の通常動画で出していないもの(国の組み合わせ)から、得点の高いものを中心に選ぶ。
  **直近14日の Shorts に出た国は使わない**(`RECENT_DAYS`。比べる相手・overlay の端の国も含む。候補が足りない問だけゆるめる)。
  1本の中で同じ国は2回出さない
- 説明欄: 各問の開始時刻のチャプター、答えの一覧(ネタバレ注意と書く)、出典
- サムネイル(1280x720)も作り、`thumbnails.set` で設定する。チャンネルの電話番号確認が済んでいないと 403 になるので、
  そのときは警告だけ出して投稿は続ける(YouTube Studio で手で設定する)
- A/B テスト用に、別のサムネイルを2つ作る: `thumbnail_b.jpg`(その回の問い)、`thumbnail_c.jpg`(「Can you get 12/12?」)。
  Actions の実行結果の Artifacts(`longform`、14日間)からダウンロードし、YouTube Studio の動画の詳細 →
  サムネイルの「テストと比較」に、設定済みのもの(a)と一緒に入れる
- 投稿の記録は `longform_history.json`(Shorts の `upload_history.json` とは別。番号も別)

自動化(`.github/workflows/longform.yml`):

- 毎週金曜 21:44 JST ごろ GitHub の定期実行で作り、日曜 9:44 JST に予約公開する。**リポジトリ変数 `LONGFORM_AUTO` が `true` のときだけ**
  (最初は Actions → longform → Run workflow で手動で試し、良ければ `true` にする)
- 手動実行の公開設定は既定で `unlisted`。`dry_run` にすると、投稿せずに Artifacts から動画だけ確認できる
- 失敗したら Issue(ラベル `longform-failure`、トークン失効なら `token-invalid`)
- 生成に約7分。YouTube API の割り当ては、動画1本 1,600 + サムネイル 50

手元で試す:

```bash
python longform.py --tts dummy --rounds 2 --history /dev/null --out out_long
```

## ウェブサイト

`docs/` を GitHub Pages で公開する(Settings → Pages → Deploy from a branch → `main` / `/docs`)。

- ホーム: https://2000re.github.io/wait-that-big/
- プライバシーポリシー: https://2000re.github.io/wait-that-big/privacy.html
- 利用規約: https://2000re.github.io/wait-that-big/terms.html

- 動画の一覧: https://2000re.github.io/wait-that-big/v/ (回ごとのページは `v/<番号>-<題名>/`)

投稿のたびに `youtube_upload.py` が `docs/data/episodes.json` に1件足して `site_gen.py` でページを作り直し、
workflow が `docs/` ごとコミットする。回のページには動画・選択肢・「答えを見る」・面積などの数字が載る
(overlay はクイズではないので、選択肢なしで答えを最初から出す)。一覧の画像は答えの直前の1コマ(`docs/img/`)。
作り直すだけなら `python site_gen.py`。

OAuth 同意画面の「アプリのホームページ」「プライバシーポリシー」「利用規約」に、この3つの URL を入れる。

## 自動投稿のセットアップ

YouTube のチャンネルは Painted When? と同じ Google アカウント(ブランドアカウント)にある。GCP プロジェクトと GitHub のリポジトリは別にする。

1. **GCP プロジェクトを新しく作る**(例: `wait-that-big`)
   - 「API とサービス」→「ライブラリ」で **YouTube Data API v3** と **Cloud Text-to-Speech API** を有効にする(Text-to-Speech は請求先アカウントの紐づけが必要。Chirp 3 HD は月100万文字まで無料)
2. **OAuth 同意画面**: 外部、アプリ名「Wait, That Big? Uploader」。スコープ `youtube.upload` と `youtube.readonly`。公開ステータスを **本番環境** にする(テストのままだとトークンが7日で切れる)
3. **OAuth クライアント ID**(種類: デスクトップアプリ)を作り、JSON をダウンロード
4. **ローカルPCで** トークンを取る:
   ```bash
   pip install google-auth-oauthlib
   python get_youtube_refresh_token.py client_secret_xxx.json
   ```
   **チャンネルの選択で必ず Wait, That Big? を選ぶ。** 最後に「認証したチャンネル: Wait, That Big?」と出ることを確かめる
5. **Text-to-Speech の API キー**を作る(「認証情報」→「API キー」。使える API を Cloud Text-to-Speech API だけに制限する)
6. GitHub の **Settings → Secrets and variables → Actions**
   - Secrets: `YT_CLIENT_ID`、`YT_CLIENT_SECRET`、`YT_REFRESH_TOKEN`、`YT_CHANNEL_ID`(4で表示される値)、`GOOGLE_TTS_API_KEY`(5のキー)
   - Variables: `AUTO_POST` = `true`(定期実行を止めたいときは `false`)
   - `YT_CHANNEL_ID` は必須。トークンのチャンネルがこれと違えば、アップロードせずに止まる(Painted When? への誤投稿防止)
7. **cron-job.org** で workflow を起動する(GitHub の `schedule` は数時間遅れるので使わない)
   - URL: `https://api.github.com/repos/2000Re/wait-that-big/actions/workflows/post.yml/dispatches`(POST)
   - ヘッダー: `Authorization: Bearer <このリポジトリの Actions に書き込める fine-grained token>`、`Accept: application/vnd.github+json`
   - 本文: `{"ref":"main","inputs":{"scheduled":"true"}}`
   - 時刻は毎日 **9:14・21:14**(日本時間)(cron 式 `14 9,21 * * *`、タイムゾーン Asia/Tokyo。予備の起動はなし)。4チャンネルの割り振りと経緯は下の「投稿時刻」の表を参照。予備の起動はない(2026-11-30〜)

手動で試すときは Actions → post → Run workflow(`dry_run` で動画だけ作る、`privacy` で公開設定)。
失敗すると Issue が立つ(リフレッシュトークンが無効になったときは `token-invalid`)。

## 出典

- 地図: [Natural Earth](https://www.naturalearthdata.com/) 1:50m Admin 0 – Countries(パブリックドメイン)
- アメリカの州の形: Natural Earth 1:50m Admin 1 – States, Provinces と 1:50m Lakes(パブリックドメイン)。湖を切り抜いて使う
- アメリカの州の面積: [アメリカ国勢調査局 State Area Measurements(2010)](https://www.census.gov/geographies/reference-files/2010/geo/state-area.html) の陸地の面積
- フォント: Liberation Sans(SIL Open Font License)

## 毎日の確認(`.github/workflows/daily-check.yml`)

毎日 03:19 JST ごろ(GitHub の schedule なので遅れることがある)に動く。手動では Actions → daily-check → Run workflow。

- **投稿が止まっていないか**(`watchdog.py`): 最後の投稿から30時間以上たっていたら Issue(ラベル `post-stalled`)を立てる。
  cron-job.org のトークン切れなどで post が起動されなかったときは post.yml 自身では何も残らないので、その見張り。
  投稿が再開すると次の確認で自動で閉じる。変数 `AUTO_POST` が `true` でないときは調べない
- **再生数の記録**(`stats.py`): 全動画の再生数・高評価・コメント数を YouTube Data API で取り、`stats.json` に残す。
  比べやすいよう、投稿から1日・3日・7日の時点の値を固定して残す(この仕組みより前の動画は最新の値だけ)。
  `stats.md` に、`upload_history.json` の項目(題名の型・版・カテゴリ・形式・美術館など、あるもの)と投稿の時間帯ごとの
  3日目の再生数の平均・中央値をまとめる。使う Secrets は投稿と同じ(`YT_CLIENT_ID`・`YT_CLIENT_SECRET`・`YT_REFRESH_TOKEN`)
- **共通ファイルのずれ**(`sync_check.py`): 4つのリポジトリの main を読み比べ、同じであるべきファイル
  (`stats.py`・`watchdog.py`・`sync_check.py`・`daily-check.yml`)が違えば sync ジョブを失敗にする。
  似ているファイル(`youtube_upload.py`・`posted_today.py` など)は、違う行数を Summary に並べる。
  1つで不具合を直したら、ほかの3つにも同じ直しが要るかを見る。中身は `python sync_check.py --diff youtube_upload.py`
- `stats.py`・`watchdog.py`・`sync_check.py` は4チャンネル(Painted When?、Guess From Space、Wait, That Big?、Too Close to Tell)で同じファイル

## YouTube Analytics の数字(2026-11-21〜、`stats.py`)

`stats.md` に、動画ごとの平均視聴割合・登録者の増加と、日別の流入元(ショート フィードからの再生の割合)も出すようにした
(YouTube Analytics API。数字は2〜3日遅れ)。使うには、次の作業が1回だけ要る。それまでは、この部分だけ飛ばして今までどおり動く。

1. Google Cloud Console(このチャンネルのプロジェクト)で、「API とサービス」→「ライブラリ」→ **YouTube Analytics API** を有効にする
2. OAuth 同意画面の「データアクセス」に、スコープ `https://www.googleapis.com/auth/yt-analytics.readonly` を追加する
3. ローカル PC で `python3 get_youtube_refresh_token.py client_secret_xxx.json` を実行し直す(スコープに yt-analytics.readonly が加わった)
4. 表示された `YT_REFRESH_TOKEN` で、GitHub の Secrets を更新する(ほかの値は変わらない)

## 最後の終わり方(2026-11-21〜)

Shorts は最後まで見られると頭からくり返される。くり返し再生につなげやすいよう、最後の読み上げのあとの間を短くした
(Painted When?・Guess From Space は、最後に冒頭と同じ拡大した場面へ戻る)。どちらの終わり方かは
`upload_history.json` の `ending` に残り、`stats.md` で比べられる。

## 視聴者のリクエスト(2026-11-21〜)

最後の一言で「次はどの国？」と聞いているので、コメントでリクエストが来る。それを次の回のお題にする。

0. **準備(1回だけ)**: コメントは API キーで読む(投稿用のトークンではコメントを読めない)。Google Cloud Console
   (このチャンネルのプロジェクト)の「認証情報」→「認証情報を作成」→「API キー」で新しいキーを作り、「API の制限」で
   **YouTube Data API v3 だけ**に制限する。GitHub の Secrets に `YT_API_KEY` として登録する
1. **候補を見る**: `.github/workflows/requests.yml` が毎日 0:03(日本時間)に `scan_requests.py` を動かし、最近30本の
   コメントから国の名前を拾って [`requests_candidates.md`](requests_candidates.md) を作り直す。その動画に出てきた国は数えない。
   時刻どおりに動かすには **cron-job.org** から起動する(2026-12-12〜。GitHub の `schedule` は半日近く遅れる日がある。
   `schedule` は起動されなかった日の予備として残す。2回動いても候補を作り直すだけ):
   - URL: `https://api.github.com/repos/2000Re/wait-that-big/actions/workflows/requests.yml/dispatches`(POST)
   - ヘッダー: 投稿(post.yml)の起動と同じ `Authorization`・`Accept`
   - 本文: `{"ref":"main"}`
   - 時刻: 毎日 **0:03**(cron 式 `3 0 * * *`、タイムゾーン Asia/Tokyo)
   公開のリポジトリなので、コメントの本文と書いた人の名前は残さない(国の名前・件数・どの回か・出せる形式だけ)
2. **出すものを選ぶ**: `requests.json` に書き足す(GitHub の画面で編集してよい)。例:
   ```json
   [
     {"id": 1, "countries": ["Australia", "Japan"], "format": null, "note": "#13 のコメント", "added": "2026-11-21"}
   ]
   ```
   `id` は重ならない番号。`format` は形式を決めたいときだけ(compare / fit / overlay / space / shape)
3. **出る**: その回の形式で出せるリクエストがあれば、ふつうの選び方より先に出す(`viewer_requests.py`)。読み上げの最初に
   「A viewer asked for this one!」、説明の最初に「Requested in the comments」と入る。投稿すると `youtube_upload.py` が
   `done`(回の番号)と `video_id` を書き足す

- 2か国の compare・fit は、ふだんの候補になくても、その2か国で作る(面積の差が5%未満の組み合わせは「何倍」と言えないので出さない。
  例: 日本とドイツ)
- 主役にできない国(国境に争いのある国・地域、遠くに海外領土があるアメリカ・フランスなど)は出せない。`requests_candidates.md` の
  「出せる形式」が空になる
- 古いリクエストから順に出す。先に出したいものは `"priority": true` を付ける
- 「何個入る？」はふだん3.6〜30個の組み合わせだけ。それより多い組み合わせは `catalog.FIT_BIG` に書いたものだけ出す
  (2026-12-02〜。ロシアにドミニカ共和国 約350個)。40個を超えると、重なりを近くの形とだけ比べて並べる(作るのに約6分)。
  ポンの音は40回くらいまでに間引き、答えの文字は長い国名でも画面に収まるよう小さくする

## 宇宙の面積比べ(2026-11-21〜、形式 `space_area`)

天体の表面全体の面積と国の面積を比べる(「冥王星の表面全体とロシア、広いのは？」)。CYCLE の宇宙の回で、
幅比べ(`space`)と交互に出す。お題は `catalog.AREA_PAIRS` の4組だけ(出し終えたら幅比べだけに戻る)。

| お題 | 天体の表面積 | 国の面積 | 結果 |
|---|---:|---:|---|
| 冥王星 vs ロシア | 1,774万 km² | 1,710万 km² | 冥王星が広い(ロシアで96%埋まる) |
| レア vs オーストラリア | 733万 km² | 774万 km² | オーストラリアが6%広い |
| チタニア vs ブラジル | 782万 km² | 852万 km² | ブラジルが9%広い |
| ケレス vs インド | 277万 km² | 329万 km² | インドが19%広い |

- 天体の表面積は NASA の平均直径から球として計算(π × 直径²)。国の面積は CIA World Factbook の総面積
  (陸と内水面、`catalog.OFFICIAL_AREA`)。差が小さいので、地図データ(Natural Earth)の面積は使わない
- 差が3%未満の組み合わせ(エリスとロシア、ケレスとアルゼンチン、ミマスとスペインなど)は、直径の誤差や天体の
  いびつな形で逆転しかねないので入れない(`catalog.AREA_MIN_GAP`)
- 見せ方: 天体の表面全体を、面積を変えずに円に広げる(ランベルト正積方位図法で、球の全体は直径が2倍の円になる)。
  同じ縮尺の国(正積の図法)をその上へ動かし、溶かして円を下から満たす。足りなければ埋まった割合、
  あふれれば、あふれた分を同じ面積の小さな円で右下に出す
- 「ロシアの東西は約9,000km」のような幅の数字は、測り方で大きく変わるので使わない

## 再生リスト(2026-11-22〜、`playlists.py`・`playlist_rules.py`)

投稿するたびに、合う再生リストへ自動で入れる(なければ公開で作る)。どの再生リストに入れるかは `playlist_rules.py`。
`python playlists.py --show` で、これまでの回がどこに入るかを確かめられる(通信なし)。

- 再生リストの操作には、リフレッシュトークンに `youtube` スコープが要る(`get_youtube_refresh_token.py` に追加済み)。
  権限のないトークンのままでも投稿は止まらず、ログに警告が出るだけ
- 取り直し: Google Cloud Console の OAuth 同意画面(データアクセス)に `.../auth/youtube` を足してから、
  `python get_youtube_refresh_token.py client_secret.json` を実行し、Secrets の `YT_REFRESH_TOKEN` を新しい値にする
- これまでの動画は、Actions の「playlists」を手動で1回動かすとまとめて入る(入っている動画は入れ直さない)
- `playlists.py` と `.github/workflows/playlists.yml` は4チャンネルで同じファイル(`sync_check.py` で確かめる)

## 投稿時刻(2026-12-06〜)

視聴者の半分以上がアメリカなので、8本ともアメリカ東部の 10時〜23時(日本時間 0時〜13時)に出す(タイムゾーン Asia/Tokyo。予備の起動はなし):

| チャンネル | 投稿(日本時間) | アメリカ東部 | cron 式 |
|---|---|---|---|
| Painted When? | 0:59・6:59 | 10:59・16:59 | `59 0,6 * * *` |
| Too Close to Tell | 3:44・9:44 | 13:44・19:44 | `44 3,9 * * *` |
| Guess From Space | 6:29・12:29 | 16:29・22:29 | `29 6,12 * * *` |
| Wait, That Big? | 3:14・9:14 | 13:14・19:14 | `14 3,9 * * *` |

(2026-12-06 に変更。12/5 の時点で、Painted When? は 0:59 の回が 12:59 の回の約2.5倍、Wait, That Big? は 9:14 の回が 21:14 の回の約1.4倍
見られていた。夜の回はアメリカの深夜・早朝に当たっていた。2026-11-30〜12-05 は Painted When? 0:59・12:59、Too Close to Tell 3:44・15:44、
Guess From Space 6:29・18:29、Wait, That Big? 9:14・21:14。それより前は Painted When? 0:17・12:17、Too Close to Tell 3:08・15:08、
Guess From Space 6:04・18:04、Wait, That Big? 9:23・21:23 の3時間おき)

cron-job.org からの起動が失敗するとその回は抜ける(daily-check の見張りは最後の投稿から30時間で知らせるので、1回だけ抜けても気づかない。
毎日の報告で抜けた回を確かめている)。
## 通常動画の予告編の Short(2026-11-24〜、`make_short.teaser_plan`)

通常動画(True Size Challenge)を投稿してから3日以内の最初の Shorts の回を、その通常動画の予告編にする(週1本。本数は増やさない)。

- 通常動画の12問から1問(「何個入る？」を優先、最初の2問は避ける)を、いつもの Shorts と同じ形で答えまで見せる
- 最後の約2.5秒、上に「Round 4 of 12 · True Size Challenge #2 / Play all 12 rounds!」の帯を重ね、最後の一言は
  「That was round 4. Want 11 more? Tap the link to play the full challenge!」
- 説明欄の1行目に通常動画のリンク。投稿記録の `teaser` に通常動画の番号が入る(同じ回の予告編は1本だけ)
- **YouTube Studio で、その Short の「関連動画」に通常動画を設定する**(API ではできない。画面にタップできるリンクが出る)
- 予告編のお題が作れなければ、ふつうの回にする(投稿は止めない)

## 通常動画の予約投稿(2026-11-24〜、`longform.scheduled_publish`)

通常動画は、前々日の金曜 21:44 JST ごろに GitHub の定期実行で作って非公開で上げ、日曜 9:44 JST に YouTube が公開する(YouTube Data API の `publishAt`)。
GitHub の定期実行は数時間遅れることがあるので、公開の36時間前に作っている(経緯: 2026-11-24 に予約投稿を始め、11-26 に作るのを前日に早め、11-28 に公開を 19:13 から朝 8:13 に、11-30 に今の曜日と時刻に変更し、作るのを前々日にした)。

- 定期実行が遅れて、公開の時刻の10分前を過ぎていたら、すぐ公開する。日付をまたいで遅れたときも、来週にはせずすぐ公開する
- 投稿記録(`longform_history.json`)の `publish_at` に公開の時刻が入る。Shorts の説明欄のリンクと予告編の Short は、
  公開の時刻を過ぎてから(公開前の動画を案内しない)
- 手動実行は今までどおり、選んだ公開設定ですぐ上げる(予約しない)

## 宇宙の回を14本に1本に(2026-11-24〜)

宇宙の3本(#7 ベスタ、#11 イオ、#20 冥王星)の1日目の再生数が 1,043〜1,398 と、全体の平均 1,902 を3〜4割下回り、
平均視聴割合も 80% 前後と一番低かったので、CYCLE の宇宙の回を2周に1回だけにした(もう1回は「重ねてみる」)。
宇宙の回では、面積比べ(space_area)の残り3組を先に出し、出し終えたら幅比べ(space)。面積比べを出し終えた時点で、
続けるかどうかを数字で決める。

## 視聴者の多い国を少し多めに(2026-11-26〜、`catalog.AUDIENCE_BOOST`)

stats.md の「視聴者の国」で、アメリカ 52%・インドネシア 14%・フィリピン 10%・インド 10%。その国(や隣の国)が出る回は、
その国の視聴者が集まった(#10 インドネシアを重ねた回はインドネシアが 56%、#19 スリランカの回はインドが 61%)。
そこで、インドネシア・フィリピン(×1.6)、インド(×1.4)が出るお題の得点を上げる。同じ国が続かない決まり
(直近4本に出た国は出さない・20本に2回まで)はそのままなので、1つの国が出るのは多くても全体の1割ほど。

## 扱う国を増やした(2026-11-26〜、64 → 105か国)

コメントに出た国(ベラルーシ・ラトビア・カメルーン)と、国境の争いがない国を41か国足した(`catalog.C`)。
争いのある国・地域(台湾・イスラエル・モロッコ・西サハラ・コソボ・ブータンなど)と、紛争中の国(シリア・イエメンなど)は入れない。
足した国はなじみの薄い国も多く、お題の候補の2/3を占めるので、出る割合を少し抑える(`catalog.NEWER_WEIGHT` = 0.75)。
リクエストで指定されたときは、この重みに関係なく出る。コメントでの言い方(Burma・UAE・Ivory Coast など)も見分ける。


日本の回(2026-11-28〜): 4本に1本ほど、日本が出るお題(何個入る？・重ねてみる・どっちが大きい？)にする(catalog.japan_due)。投稿記録の category が "japan"。

差別化(2026-11-29〜): 上の小見出しを「TRUE SIZE · REAL AREA DATA」にした(本当の面積のデータで比べていることを出す)。コメントのリクエストの回は小見出しを「REQUESTED BY VIEWERS」にし、題名の頭に「You asked!」を付ける(2026-12-03 に「Viewer request:」、読み上げを「A viewer asked for this one!」に変えた。リクエストしていない人に「頼んでいない」と言われたため)。

面積の注記(2026-11-29〜。episodes.AREA_NOTES): デンマークは本土だけの面積(グリーンランド・フェロー諸島を除く)なので、デンマークが出る回は画面の下と説明欄にそう書く。

宇宙の回(space・space_area)は 2026-11-30 にやめた。CYCLE の space の枠は、いつも「重ねる」(overlay)にする(catalog.next_format)。3日目の再生数が 1,260〜1,564 とどの形式より低く、平均視聴割合も一番低かったため。

## アメリカの州(2026-12-02〜、`data/states.geojson`・`catalog.STATES`)

「Michigans to Afghanistan」のようなリクエストに応えるため、アメリカの州を足した。**ふだんの候補には入れず、
視聴者のリクエスト(`requests.json`)のときだけ**、比べっこ・何個入る？で出す(州と国、州と州)。

- 形: Natural Earth の州の形は五大湖の上まで含むので、Natural Earth の湖を切り抜く。地図の下地には州の境を描かず、
  お題に出る州だけ色を付けて重ねる(`media.base_map`)
- 面積: 国勢調査局の**陸地の面積**(水面を含めない)。ミシガン州は水面を含めると 250,487 km²、陸地は 146,435 km² で大きく違う。
  画面の下と説明欄に「Michigan = land area only (U.S. Census Bureau), not counting lakes or coastal waters」と出す(`episodes.AREA_NOTES`)
- 入れない州: 湖を切り抜いた形の面積が陸地の面積と5%より大きくずれる州(ルイジアナ +6.7%・マサチューセッツ +5.1%。海の入り江が形に入る)、
  同じ名前の国があるジョージア。ワシントン D.C. は州ではない
- コメントの「Michigans」のような複数形も拾う(`viewer_requests.aliases`)
- 作り直すとき: `python tools/prepare_states.py <admin_1 の geojson> <lakes の geojson> <国勢調査局のページを保存した HTML>`

同じ日に、アフガニスタンを扱う国に足した。パキスタンとの国境線(デュランド線)をアフガニスタン側が認めていないが、
国の範囲そのものの争いではないので、比べっこ・何個入る？・重ねるには出す。国境線を主役に見せる形当てには出さない(`SHAPE_EXCLUDE`)。

## カシミールの国境の注記(2026-12-03〜、`episodes.KASHMIR_NOTE`)

地図(Natural Earth)は、それぞれの国が実際に治めている範囲で国境を引いている。インドの公式の地図はパキスタン・中国が治める
カシミールの一部(ギルギット、ムザファラバード、アクサイチン)もインドに含むので、「Indian map is wrong」というコメントが来た。
インド・パキスタン・中国が出る回は、画面の下と説明欄に「Borders shown as currently administered (Natural Earth); parts of
Kashmir are disputed」と出す(どちらが正しいとは言わない)。注記が2つ重なるときは1行ずつに分ける(`episodes.note_lines`)。


## ルートアート(2026-12-05〜、形式 `route`、`route_art.py`)

街の本当の道をたどる自転車のルートで国の形を描き、「どの国？」を3択で当てる。#44 以降の、番号を4で割った余りが3の回
(`catalog.route_due`、4本に1本。#47 から)。ほかの回と比べる新しい形式の実験なので、10本くらいたまるまでほかの変更は入れない。

- 流れ: 「This bike route through Tokyo draws a country. Can you guess which one?」→ 3択 → 約10秒かけて線が伸びる(距離の数字が増える)
  → 答えで国の形を金色で重ね、距離と自転車での時間を言う → 「Which city should we draw in next?」
- 国の形: Natural Earth のいちばん大きい輪(本土。イギリスはグレートブリテン島)を、長い方 9 km に縮める。形のはっきりした国だけ(`route_art.COUNTRIES`)
- 街: `route_art.CITIES` の20の街(中心の経緯度)
- ルート: 輪郭に沿って70の通過点を置き、OSRM(FOSSGIS の routing.openstreetmap.de、自転車)でつなぐ。距離と時間は経路検索の結果のまま
  (実際に走ったわけではない。説明欄にそう書く)
- 出来の判定: ルートと輪郭の平均の離れが形の大きさの2%以下、ルートの長さが輪郭の2.2倍以下。だめなら中心を2 kmずらして試す(3回まで)。
  ルートアートが2つ続けて作れなければ、その回はいつもの形式にする(投稿は止めない)
- 地図: EOX::Maps の OpenStreetMap 地図(osm_3857)。利用条件は出典の表示(WMTSCapabilities の AccessConstraints)。画面と説明欄に
  「OpenStreetMap { Data © OpenStreetMap contributors, Rendering © EOX and MapServer }」と書く
- 負荷: タイルは `route_cache/` に保存し(GitHub Actions では actions/cache で引き継ぐ)、通信は1本ずつ0.3秒以上あける。経路検索は1回の試しで1回
- 試す: `python make_short.py --tts dummy --format route --out /tmp/x`

## 通常動画を「地図に引き伸ばされている国トップ5」に(2026-12-05〜、`rankings.py`)

11/30 のサンプルが好評だったので、12問のクイズ(True Size Challenge)をやめて、ランキングの形にした(`longform.LONG_FORMAT = "ranking"`。
`--quiz` で前のクイズも作れる)。約80秒。毎週 `rankings.RANKINGS` を順に回す(世界トップ5 → 6〜10位 → アジア → 南北アメリカ → 南半球 → ヨーロッパ。
全部出したら最初から)。

- 引き伸ばされ方 = メルカトル図での本当の場所の見かけの面積 ÷ 同じ形を赤道まで動かしたときの見かけの面積(地図データから計算)
- 本体が国全体の97%未満の国(アラスカ・ハワイのあるアメリカなど)は入れない。グリーンランドは「デンマークの自治領」と添える
- 5位から1位へ、国を赤道まで動かして「地図では赤道の何倍に見えるか」を言う。チャプター・サムネイル(1位の場面)つき
- 投稿記録(`longform_history.json`)の `ranking` にランキングの key。再生リストは「Stretched by the Map: Top 5 Rankings」
- クイズの1問を切り出す予告編の Short はやめた(`make_short.TEASER_ENABLED = False`)。Shorts の説明欄には今週の通常動画の題名とリンクを出す
- 試す: `python longform.py --history longform_history.json --tts dummy --out out_long`

## 12/5 の議題7・9(2026-12-05〜)

- **議題9 英語以外の国名**: コメントの国名を、Natural Earth の25言語の国名(`data/country_names.json`。日本語・ロシア語・インドネシア語・
  ベトナム語・スペイン語など)でも拾う。漢字・かな・ハングル・タイ文字の国名は、前後に空白がなくても拾う(「日本とベトナム」)。
  綴りの違い(「Казакстан」)までは拾わない。動画は変わらないので、1チャンネル1つずつの決まりの外で入れた
- **議題7 大きな「何個入る？」**: リクエストの「何個入る？」は、ふだんの範囲(3.6〜30個)を超えても作る(`catalog.FIT_BIG` に書かなくてよい)。
  並べる時間のため `viewer_requests.FIT_REQUEST_MAX`(400個)まで。それより多ければ比べっこにする

## 日本の都道府県と、州・都道府県をふだんの出題に(12/5 の議題11)

- **都道府県**(`data/prefectures.geojson`、`tools/prepare_prefectures.py`): Natural Earth 1:10m の都道府県の形と、国土地理院の
  「全国都道府県市区町村別面積調」(令和8年7月1日)の面積。42都道府県。北海道は国土地理院の面積に北方領土を含む(国境に争いのある地域)ので
  入れない。形の面積が国土地理院の面積と5%より大きくずれる沖縄・鹿児島・和歌山・鳥取も入れない。形は本土と近くの島だけを描く
  (東京の伊豆・小笠原は描かない。面積は島を含む)。読み上げは「Osaka Prefecture」(東京は Tokyo)。画面と説明欄に
  「Prefecture areas: Geospatial Information Authority of Japan (July 2026)」と出す。コメントの「大阪府」「大阪」も拾う
- アメリカの州と同じく、今はリクエストのときだけ出す
- **ふだんの出題にも入れる**のは `catalog.STATES_IN_POOL`(今は False)。WTB のルートアートの実験が終わってから True にする
  (比べっこの候補 339 → 537、何個入る？ 1,894 → 6,314)
- 面積の表示: 2万 km² 未満は百の位まで出す(東京 2,200 km²。それまでは「2,000 km²」と千の位で丸めていた)

## 2026-12-05: 「1チャンネル1つずつ」の決まりをやめ、12/5 に作った仕組みをすべてオンにした

ユーザーの依頼。結果は 12/19 の確認で、オンにした日(12/5)の前後で比べる(どれが効いたかは切り分けにくい前提)。
Shorts のサムネイル(`youtube_upload.SHORTS_THUMBNAIL = True`)もオン。

## クリミアの注記(2026-12-06〜、`episodes.CRIMEA_NOTE`)

地図(Natural Earth)ではクリミアがロシアの中に描かれ、面積もロシアに入っている。クリミアは国際的にはウクライナの一部とされている
(国連総会決議 68/262)ので、ロシア・ウクライナが出る回は、画面の下と説明欄に「Map data (Natural Earth) shows Crimea with Russia;
it is internationally recognized as part of Ukraine」と出す(カシミールの注記と同じ仕組み)。通常動画のランキングの説明欄にも出す。
あわせて、すべての Shorts の説明欄に「Just a size comparison: we only compare area, not which country is better or stronger.」を入れている。

## リクエストをルートアートより先に(2026-12-06〜)

まだ出していない視聴者のリクエストがあるときは、ルートアートの枠(4本に1本)をそのリクエストの形式(比べっこ・何個入る？など)に回す
(`make_short.py`。優先の印 → 番号の小さい順)。ユーザーの判断: 「ルートアートはあとででも構わない」。比べっこの枠が少なく、
リクエストが1か月以上待つことになっていたため。リクエストがなくなれば、ルートアートに戻る。
比べっこのリクエストが待っているときは、重ね合わせ(いちばん多い形式)の枠も比べっこに回す(2026-12-06〜)。
