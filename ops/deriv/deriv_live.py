#!/usr/bin/env python3
"""Deriv のデモ口座で、theoption の深夜の脚と木曜ロールを自動で買う(v0.1、追補313。ユーザー決定 2026-12-16「15万で行こうと思います」「進めて」= まずデモで試す)。
- 既定はデモ口座(口座の一覧から account_type が "demo" のものだけを使う)。本口座で動くのは、deriv_config.json(deriv_real.ps1 -On が作る)に account = real・確認の言葉・1 本の額・止める線・開始日がそろい、開始日を過ぎた時だけ(v0.9)。
- 脚(JST): USDJPY 02:00 上(4 時間)・AUDJPY 02:00 上(4 時間)・USDJPY 05:00 上(1 時間)= 火〜金、直前 4 時間に下げた日だけ。
           木曜ロール = NY 水曜 17:00 の 5 分後に USDJPY 下(1 時間)。金利差が 2pp 以上の間だけ(ROLL_ON)。
- 倍率が MIN_RATIO 未満なら見送る。1 脚 1 日 1 回(lock)。記録は <out>/deriv/deriv_trades.csv と deriv_<日付>.jsonl。
- 鍵: ユーザー環境変数 DERIV_PAT(個人アクセストークン、scope = trade)と DERIV_APP_ID。チャットやリポジトリには置かない。
使い方: python deriv_live.py --check | --plan | --run | --settle [--out DIR]
"""
import argparse, asyncio, csv, datetime as dt, json, math, os, re, ssl, sys, time, urllib.request, urllib.error
VERSION = "0.17"; REST = "https://api.derivws.com"; JST = dt.timezone(dt.timedelta(hours=9)); UTC = dt.timezone.utc   # v0.2: zoneinfo を使わない(Windows には時間帯のデータが無く、起動できなかった)
REPEAT = 3   # v0.6(ユーザー 2026-12-18「複数回かけてボリュームを高める事もできますか」): 1 契約の払い戻しの上限は 100 ドル(賭け金 約 55 ドル)。同じ脚を続けて REPEAT 本買えるかをデモで確かめる。断られたらその脚はそこで止める
STAKE = 50.0; MIN_RATIO = 1.75; MAX_PAYOUT = 100.0; WINDOW_BEFORE_S = 240; WINDOW_AFTER_S = 150; ROLL_ON = False;   # v0.4(追補320): Deriv は 21:50〜23:00 UTC(冬の 06:50〜08:00 JST)に取引を受け付けない(2026-12-17 の実測)→ 木曜ロールは置けない
ROLL_DELAY_MIN = 5
NIGHT = [dict(id="UJ02", sym="frxUSDJPY", ct="CALL", hm=(2, 0), dur=240, cond="down4h"), dict(id="AJ02", sym="frxAUDJPY", ct="CALL", hm=(2, 0), dur=240, cond="down4h"),
         dict(id="UJ05", sym="frxUSDJPY", ct="CALL", hm=(5, 0), dur=60, cond="down4h")]
# v0.5(追補323 Q164・ユーザー決定 2026-12-17「進めて」): 条件つきの総当たり(2012〜2019 で見つけ 2020〜2026 で答え合わせ)を両方通った、夜の円の戻りの未採用のセル。
#   Deriv は 1 契約の払い戻しに上限があるので、通貨と時刻を増やして本数を増やす。04:00 の 3 本は 2 時間(06:00 JST 判定)。03:58 のタスクが要る(deriv_setup.ps1)。
NIGHT += [dict(id="EJ02", sym="frxEURJPY", ct="CALL", hm=(2, 0), dur=240, cond="down4h"), dict(id="UJ04", sym="frxUSDJPY", ct="CALL", hm=(4, 0), dur=120, cond="down4h"),
          dict(id="EJ04", sym="frxEURJPY", ct="CALL", hm=(4, 0), dur=120, cond="down4h"), dict(id="GJ04", sym="frxGBPJPY", ct="CALL", hm=(4, 0), dur=120, cond="down4h")]
# v0.7(追補336〜338 Q174・ユーザー決定 2026-12-18「お願いします」): USDJPY の 1 時間を、毎正時ではなく 15 分きざみの時刻に分けて建てる(04:15〜04:45 は通年、05:15・05:45 は冬だけ)。
#   正時の 04:00 建ての 1 時間は 55% に届かず、04:15〜04:45 は 58〜63%。時刻を分けるとぶれが減る。記録を分けるため、この 5 本は 1 本ずつ(rep=1)。05:30 は直近が弱く見送り。タスクが 5 つ要る(deriv_setup.ps1)。
NIGHT += [dict(id="UJ0415", sym="frxUSDJPY", ct="CALL", hm=(4, 15), dur=60, cond="down4h", rep=1), dict(id="UJ0430", sym="frxUSDJPY", ct="CALL", hm=(4, 30), dur=60, cond="down4h", rep=1),
          dict(id="UJ0445", sym="frxUSDJPY", ct="CALL", hm=(4, 45), dur=60, cond="down4h", rep=1), dict(id="UJ0515", sym="frxUSDJPY", ct="CALL", hm=(5, 15), dur=60, cond="down4h", rep=1, winter=True),
          dict(id="UJ0545", sym="frxUSDJPY", ct="CALL", hm=(5, 45), dur=60, cond="down4h", rep=1, winter=True)]
# v0.8(追補352・353 Q180・ユーザー決定 2026-12-19「お願いします」): 月曜 10:00 JST の AUDCHF、3 時間、Rise(条件なし・1 本)。
#   通貨 15 × 15 分きざみ × 長さ 9 種類の総当たりで、夜の円のほかに両方の期間を通った唯一の系統(63.3% → 60.1%、直近 3 年 63.6%)。10:00 の一点に集まるので時刻は分けない。
#   この商品があるか・倍率・約定を確かめる。09:58 のタスクが要る(deriv_setup.ps1)。
MONDAY = [dict(id="ACM10", sym="frxAUDCHF", ct="CALL", hm=(10, 0), dur=180, cond=None, rep=1)]
# ---- v0.9(追補365・ユーザー決定 2026-12-22「でりぶも…始めようと」「12本を12ドルで」): 本口座で動かす切り替え ----
# 既定はデモのまま。本口座で動くのは、deriv_config.json に account = "real"・real_confirm = REAL_CONFIRM・start(開始日)があり、その日を過ぎている時だけ。
# 本口座では: 全部の脚を 1 本ずつ(続けて買う試しはしない)、1 本の額は設定の stake(REAL_STAKE_MAX 以下)、記録は別の場所(…_real)。
# 止める線(max_dd): 確定した損益の最高値からの落ち込み + まだ決まっていない賭け金 + これから買う 1 本 が max_dd ドルを超えるなら買わない(v0.17)。
#   28 USD・930 USD なら、確定した落ち込みが 902 USD を超えた所で止まり、設定を直すまで再開しない。まだ決まっていない分が理由の見送りは、その契約が勝てば次の脚から再開する。
# 米ドル建て以外の口座・デモの接続先は使わない。
# v0.17(追補420): 本口座を始める前の点検で見つけた 4 つの穴をふさぐ。
#   (1) 止める線は確定した分だけを見ていて、まだ開いている契約が全部負けると、線を最大 7 本分こえる形だった
#       → 「確定した落ち込み + まだ決まっていない賭け金 + これから買う 1 本」が線をこえるなら買わない(= 全部負けても線の中)。
#   (2) 注文の返事が届かない・買った直後に機械が止まると、その契約が記録に残らず、止める線の計算からも抜けた
#       → 送る前に「送信中」の行を書く。返事が届かなければ「不明」として残し、賭け金を失うかもしれない額に数える(出し直さない)。
#   (3) 設定ファイルが壊れていると、知らせずにデモで動いた → 何も買わずに終わる(デモにも切り替えない)。
#   (4) 起動が重なると、後から書いた方が先の行を消すことがあった → 読み直してから書き終わるまで、ほかの起動を待たせる(deriv_trades.busy)。書くのは自分の行だけ。
#   (5) csv が消える・空になる・古い版に戻ると、止める線が知らせずに 0 から数え直しになった → 発注の印(locks)があるのに行が無い脚も、失うかもしれない額に数え、error を残す。
#   (6) 読めない損益・賭け金・知らない状態の行は「失っていない」と数えていた → 失ったもの・まだ決まっていないものとして数える。
#   (7) 途中で落ちた時に何も残らなかった → 理由を jsonl の error に残す。返事が遅れた時は、同じ接続で次の脚を買わない(前の返事を次の脚の答えと取り違えないため)。
#   「不明」「送信中」の行の直し方: 業者の画面で確かめ、買えていなければ status を 拒否 に、買えていれば contract_id を入れて status を open にする(次の決済で結果が入る)。csv は開いたままにしない(その間は買わない)。
REAL_CONFIRM = "REAL-MONEY-I-UNDERSTAND"; REAL_STAKE_MAX = 55.0; REAL_STAKE_MIN = 0.5
# v0.10(追補392・ユーザー決定 2026-12-24「7本に絞ってください」): 本口座で買うのは 7 本だけ(追補341 Q174 の、両方の期間で安定していた組)。
#   外すのは UJ02・UJ04・UJ0415(足を引っぱる 3 本)と GJ04・AJ02・月曜の ACM10。デモは今までどおり全部の脚。本口座に切り替えた機械では、外した脚は買わない・記録もしない。
#   額(ユーザー決定 2026-12-24「落ち込みを15万円にしてください」): 7 本の 15 年の最大の落ち込み(賭け金 33 本ぶん)が約 15 万円になる 1 本 28 USD、止める線 930 USD(deriv_real.ps1 の既定)。
REAL_LEGS = frozenset(("EJ02", "EJ04", "UJ05", "UJ0430", "UJ0445", "UJ0515", "UJ0545"))
# v0.11(追補394・395 Q201・Q205・ユーザー決定 2026-12-25「お願いします」): 木曜の日替わりをまたぐ USDJPY の下を、デモで 1 本記録する(本口座では買わない)。
#   NY 水曜 17:00 の ROLL4H_BEFORE_MIN 分前(冬 05:50 JST・夏 04:50 JST の木曜)に建て、4 時間後に判定。金利差(米国の政策金利の上限 − 日本)が ROLL4H_MIN_GAP 以上の間だけ。
#   金利が変わったら RATE_GAP を直す(2026-12 時点 2.75)。本口座の 7 本の USDJPY の上がまだ開いている朝は見送る(同じ通貨の上と下を同時に持たない)。
#   新しいタスクは要らない: 5 分前に動く既存のタスク(冬 05:43・夏 04:43)が、この脚だけ早めに拾って建てる時刻まで待つ(before)。
RATE_GAP = 2.75; ROLL4H_MIN_GAP = 2.0; ROLL4H_BEFORE_MIN = 70; ROLL4H_MIN_RATIO = 1.60
def roll4h_time(day_jst):
    """その JST の日に来る「NY 水曜 17:00 の ROLL4H_BEFORE_MIN 分前」(JST)。無ければ None。"""
    for back in (0, 1):
        nyd = day_jst - dt.timedelta(days=back)
        if nyd.weekday() != 2: continue
        t = (dt.datetime(nyd.year, nyd.month, nyd.day, 17, 0, tzinfo=dt.timezone(dt.timedelta(hours=-4 if us_dst(nyd) else -5))) - dt.timedelta(minutes=ROLL4H_BEFORE_MIN)).astimezone(JST)
        if t.date() == day_jst: return t
    return None
# v0.12(追補397・ユーザー 2026-12-26「金利差を自動で読むようにできますか」): 金利差を OECD の公開の統計(日米の翌日物金利、月次)から読む。
#   読むのは決済のタスク(--settle)の時だけ、1 日 1 回。発注の直前には読まない。結果は <out>/rate_gap.json に置き、発注の時はそのファイルを見る。
#   翌日物の金利差は、政策金利の差(米国は上限)より 0.08〜0.27 小さい(2017〜2026 の金利が動かなかった 86 か月の実測、中央 0.16)。
#   政策金利の差 2.0 は翌日物で 1.73〜1.92、1.75 は 1.48〜1.67 にあたるので、線は ROLL4H_MIN_GAP − RATE_GAP_ON_ADJ = 1.70 に置く。
#   月の平均が翌月に出る統計なので、金利が動いてから 2〜9 週間遅れる。だから手で書いた RATE_GAP(政策金利の差)も残し、どちらかが線を割ったら出さない。
#   ファイルが無い・RATE_GAP_MAX_AGE_D 日より古い・値がおかしい時は、手で書いた RATE_GAP だけで判定する(今までと同じ)。
# v0.13(追補399・ユーザー 2026-12-26「全て2パーセント以上はデモでお願いします」): 同じ形を、金利差が ROLL4H_MIN_GAP 以上のほかの通貨にも(デモだけ)。
#   金利の高い方の通貨を、付け替えの前に売る向き: GBPJPY 下・AUDJPY 下・EURJPY 下・EURUSD 上(米国 − ユーロ圏)。AUDUSD は過去の計算で通らなかったので入れない(Q206)。
#   POLICY は手で書いた政策金利(米国は上限)。金利が変わったら直す。USDJPY だけは今までどおり RATE_GAP を使う。読めた翌日物(rate_gap.json の rates)があれば、それも線(1.70)以上の時だけ。
#   裏づけは通貨で違う: GBPJPY は Q202 で通過 / AUDJPY は 2016 年以降の 4 時間の形だけ通過(2012〜16 年は 50.8% で通らず、Q206)/ EURJPY は直近の該当が無く未判定(Q202 の 75.9% は参考)/ EURUSD の上は Q206 で通過。
#   読めた翌日物の線は通貨ごと(2017〜2026 の実測で、政策金利の差 2.0 を取りこぼさず、1.75 を通さない幅): ROLL4H_ADJ。USDJPY は 0.30 のまま。
#   この塊(デモだけ)は何が起きても例外を出さない(POLICY の書きまちがいで本口座の発注を止めない)。
# v0.14(追補400・Q208、ユーザー 2026-12-26「お願いします」): スイスフラン・NZ ドル・カナダドルの 16 組を計算し、通った組のうち Deriv にある 2 本を足す(デモだけ): USDCHF 下・GBPCHF 下。
#   通らなかった組(AUDCHF・EURCHF・NZD の組など)は入れない。CADJPY は通ったが Deriv に無い。スイスの金利は OECD の系列が政策金利と別物なので、手で書いた POLICY だけで判定する。
ROLL4H_ADJ = {"ROLL4H_GJ": 0.18, "ROLL4H_AJ": 0.12, "ROLL4H_EJ": 0.20, "ROLL4H_EU": 0.18, "ROLL4H_UC": 0.30, "ROLL4H_GC": 0.30}
# v0.15(追補406): 手で書いた政策金利を 12 月の決定に合わせた。米国 4.00 → 4.25(12/9)、日本 1.25 → 1.50(12/18)、ユーロ圏 2.50 → 2.75(12/17 決定・12/23 から)。
#   英国 4.00(12/17 据え置き)・豪州 4.85(12/8 据え置き)・スイス 0.00 は同じ。USDJPY の差は 2.75 のまま(両方 0.25 上がった)= RATE_GAP は変えない。出る脚は変わらない。
POLICY = {"USD": 4.25, "JPY": 1.5, "GBP": 4.0, "AUD": 4.85, "EUR": 2.75, "CHF": 0.0}   # 2026-12-28 時点
ROLL4H_MORE = (("ROLL4H_GJ", "frxGBPJPY", "PUT", "GBP", "JPY"), ("ROLL4H_AJ", "frxAUDJPY", "PUT", "AUD", "JPY"), ("ROLL4H_EJ", "frxEURJPY", "PUT", "EUR", "JPY"), ("ROLL4H_EU", "frxEURUSD", "CALL", "USD", "EUR"),
               ("ROLL4H_UC", "frxUSDCHF", "PUT", "USD", "CHF"), ("ROLL4H_GC", "frxGBPCHF", "PUT", "GBP", "CHF"))
OECD_AREAS = {"JPN": "JPY", "USA": "USD", "GBR": "GBP", "AUS": "AUD", "EA20": "EUR"}
def manual_gap(hi, lo):
    try: g = float(RATE_GAP if (hi, lo) == ("USD", "JPY") else POLICY[hi] - POLICY[lo]); return round(g, 3) if math.isfinite(g) else float("-inf")
    except Exception: return float("-inf")   # 読めない値 = 出さない
OECD_URL = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_KEI@DF_KEI,4.0/JPN+USA+GBR+AUS+EA20.M.IRSTCI.PA._Z._Z._Z?lastNObservations=3&format=csvfile"
RATE_GAP_ON_ADJ = 0.30; RATE_GAP_MAX_AGE_D = 45; RATE_GAP_FILE = "rate_gap.json"
def parse_oecd(text, today):
    """OECD の csv から、日米の両方がそろっている最新の月の翌日物金利を取り出す。おかしければ None。"""
    v = {a: {} for a in OECD_AREAS}
    for r in csv.DictReader(text.splitlines()):
        try:
            a, t = r["REF_AREA"], r["TIME_PERIOD"]
            if a not in v or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", t) or r.get("FREQ") != "M" or r.get("MEASURE") != "IRSTCI" or r.get("UNIT_MEASURE") != "PA" or r.get("TRANSFORMATION") != "_Z": continue
            x = float(r["OBS_VALUE"])
        except (KeyError, ValueError, TypeError): continue
        if math.isfinite(x): v[a].setdefault(t, x)
    both = sorted(set(v["JPN"]) & set(v["USA"]))
    if not both: return None
    t = both[-1]; j, u = v["JPN"][t], v["USA"][t]; age = today.year * 12 + today.month - (int(t[:4]) * 12 + int(t[5:7]))
    if not (-1.0 <= j <= 15.0 and -1.0 <= u <= 15.0) or not (0 <= age <= 4): return None   # 範囲外・先の月・4 か月より古い
    rates = {OECD_AREAS[a]: round(m[t], 3) for a, m in v.items() if t in m and -1.0 <= m[t] <= 15.0}   # v0.13: 同じ月の値がある通貨だけ(日米のほかは無くてもよい)
    return {"gap": round(u - j, 3), "usd": round(u, 3), "jpy": round(j, 3), "rates": rates, "period": t, "fetched": today.isoformat(), "source": "OECD KEI IRSTCI"}
def read_rate_gap(out):
    try:
        with open(os.path.join(out, RATE_GAP_FILE), encoding="utf-8") as f: d = json.load(f)
        g = d["gap"]; dt.date.fromisoformat(d["fetched"])
        if isinstance(g, bool) or not isinstance(g, (int, float)) or not math.isfinite(g) or not -16.0 <= g <= 16.0: return None
        return d
    except Exception: return None   # 壊れたファイルは「無い」と同じ扱い(発注を止めない)
def fresh(d, today): return bool(d) and 0 <= (today - dt.date.fromisoformat(d["fetched"])).days <= RATE_GAP_MAX_AGE_D
def update_rate_gap(out, log, today, get=None):
    """1 日 1 回、OECD から読んでファイルを書き換える。失敗したら前のファイルを残す。"""
    old = read_rate_gap(out)
    if old and old.get("fetched") == today.isoformat(): return old
    try:
        if get is None:
            ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
            get = lambda: urllib.request.urlopen(urllib.request.Request(OECD_URL, headers={"User-Agent": "python-urllib"}), timeout=20, context=ctx).read().decode("utf-8", "replace")
        new = parse_oecd(get(), today)
    except Exception as e: log.write("rate_gap", {"error": repr(e)[:160]}); return old
    if not new: log.write("rate_gap", {"error": "読めない・値がおかしい"}); return old
    if fresh(old, today) and abs(new["gap"] - float(old["gap"])) > 1.5:   # 前の値が新しい間だけ、急な動きを疑う(古くなったら新しい値を採る = 固まらない)
        log.write("rate_gap", {"error": "前の値から 1.5 を超えて動いた(採らない)", "new": new, "old": old}); return old
    p = os.path.join(out, RATE_GAP_FILE); tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(new, f, ensure_ascii=False)
    os.replace(tmp, p); log.write("rate_gap", dict(new, roll4h=roll4h_gate(out, today))); return new
def pair_gate(out, today, hi, lo, adj=RATE_GAP_ON_ADJ):
    """その通貨の組でロールの脚を出すか。手で書いた政策金利の差が線以上で、かつ、読めた金利差(翌日物)が新しければそれも線以上の時だけ。"""
    if manual_gap(hi, lo) < ROLL4H_MIN_GAP: return False
    d = read_rate_gap(out) if out else None
    if not fresh(d, today): return True
    if (hi, lo) == ("USD", "JPY"): g = float(d["gap"])
    else:
        r = d.get("rates"); ok = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and -1.0 <= x <= 15.0
        if not isinstance(r, dict) or not ok(r.get(hi)) or not ok(r.get(lo)): return True   # その通貨が読めていない → 手で書いた値だけ
        g = r[hi] - r[lo]
    return round(g, 3) >= round(ROLL4H_MIN_GAP - adj, 3)
def roll4h_gate(out, today): return pair_gate(out, today, "USD", "JPY")
ROLL4H_MORE_OK = None   # v0.13: main が {脚の名前: 出すか} を入れる。None の間は手で書いた POLICY で判定
ROLL4H_OK = None   # main が roll4h_gate の結果を入れる。None の間は手で書いた RATE_GAP で判定
def opposite_open(rows, leg):
    """本口座の脚(REAL_LEGS)のうち、同じ通貨で向きが逆の契約が、この脚を建てる時刻にまだ開いているか。"""
    for r in rows:
        if r.get("symbol") != leg["sym"] or r.get("contract_type") == leg["ct"] or not r.get("contract_id") or not r.get("t_buy_utc"): continue
        if str(r.get("leg", "")).split("#")[0] not in REAL_LEGS: continue
        try: end = dt.datetime.strptime(r["t_buy_utc"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC) + dt.timedelta(minutes=int(float(r["duration_min"])))
        except (ValueError, TypeError): continue
        if end > leg["t"]: return r.get("leg")
    return None
def load_cfg(path=None):
    p = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "deriv_config.json")
    if not os.path.exists(p): return {}   # 設定が無い = デモ
    try:
        with open(p, encoding="utf-8-sig") as f: c = json.load(f)
    except Exception as e: return {"broken": repr(e)[:120]}
    return c if isinstance(c, dict) else {"broken": "中身の形が違う"}
def cfg_problem(cfg):
    """v0.17: 設定はあるのに、そのままでは本口座で動かせない理由。問題が無ければ None(設定が無い・デモ・正しい本口座の設定)。"""
    if cfg.get("broken"): return f"deriv_config.json が読めない({cfg['broken']})"
    if not cfg or cfg.get("account") == "demo": return None
    if cfg.get("account") != "real": return "deriv_config.json の account が real でも demo でもない"
    try: dt.date.fromisoformat(str(cfg.get("start")))
    except ValueError: return "deriv_config.json の開始日(start)が読めない"
    return None if real_mode(dict(cfg, start="2000-01-01"), dt.date(2000, 1, 2)) else "deriv_config.json の確認の言葉・1 本の額・止める線のどれかが正しくない"
def real_mode(cfg, today):
    """本口座で動かす条件がそろっていれば設定(stake・max_dd)を返す。そろっていなければ None(= デモ)。"""
    try:
        if cfg.get("account") != "real" or cfg.get("real_confirm") != REAL_CONFIRM: return None
        if today < dt.date.fromisoformat(str(cfg.get("start"))): return None
        stake = float(cfg.get("stake")); mdd = float(cfg.get("max_dd"))
        if not (REAL_STAKE_MIN <= stake <= REAL_STAKE_MAX) or not 0 < mdd < 1e6: return None
        return {"stake": stake, "max_dd": mdd}
    except Exception: return None
def num(x):
    try: v = float(x)
    except (TypeError, ValueError): return None
    return v if math.isfinite(v) else None
def dd_state(rows):
    """確定した行(won / lost)を日付・買った時刻の順に並べ、損益の累計・最高値・落ち込みを返す。"""
    cum = pk = 0.0
    for r in sorted((r for r in rows if r.get("status") in ("won", "lost", "sold", "cancelled")), key=lambda r: [[int(x) for x in re.findall(r"\d+", str(r.get(k)))] for k in ("date", "t_buy_utc")]):   # 数字で並べる(表計算ソフトで保存し直して 2027/1/5 の形になっても順番が変わらない)
        x = num(r.get("profit")); cum += x if x is not None else -abs(num(r.get("stake")) or REAL_STAKE_MAX)   # v0.17: 読めない損益は、賭け金の全額を失ったものとして数える
        pk = max(pk, cum)
    return {"cum": round(cum, 2), "peak": round(pk, 2), "dd": round(pk - cum, 2)}
def at_risk(rows):
    """v0.17: まだ損益が決まっていない賭け金の合計。open = 開いている契約、送信中 = 返事を待つ間に止まった注文、不明 = 返事が届かず買えたか分からない注文。"""
    s = 0.0
    for r in rows:
        if r.get("status") in ("won", "lost", "sold", "cancelled", "見送り", "拒否", ""): continue   # 知らない書き方の行も、決まっていないものとして数える
        s += abs(num(r.get("stake")) or REAL_STAKE_MAX)
    return round(s, 2)
def unrecorded(out, rows):
    """発注の印(locks)があるのに、csv にその脚の行が無いもの(csv が消えた・古い版に戻った・書く前に止まった)。「発注済み(lock)」の見送りの行は、行があるうちに入れない。"""
    d = os.path.join(out, "locks"); day = lambda r: "-".join(f"{int(x):02}" for x in re.findall(r"\d+", str(r.get("date"))))   # 2027/1/5 の形でも 2027-01-05 と見る
    have = {f"{day(r)}_{r.get('leg')}.lock" for r in rows if "(lock)" not in str(r.get("note"))}
    return sorted(f for f in os.listdir(d) if f.endswith(".lock") and f not in have) if os.path.isdir(d) else []
def room(rows, stake, max_dd):
    """v0.17: 止める線の中であと何本買えるか(まだ決まっていない分も、これから買う分も、全部負けるとして)。"""
    return max(0, math.floor((max_dd - dd_state(rows)["dd"] - at_risk(rows)) / stake + 1e-9))
COLS = ["date", "leg", "symbol", "contract_type", "duration_min", "t_buy_utc", "stake", "payout", "ratio", "spot", "ref_spot", "contract_id", "status", "profit", "note"]

def us_dst(d):
    """米国の夏時間の日か(3 月の第 2 日曜 〜 11 月の第 1 日曜の前日。17:00 の判定にはこれで足りる)。"""
    def nth_sun(y, m, n): f = dt.date(y, m, 1); return f + dt.timedelta(days=(6 - f.weekday()) % 7 + 7 * (n - 1))
    return nth_sun(d.year, 3, 2) <= d < nth_sun(d.year, 11, 1)

# v0.3(追補315 Q161): 日銀の会合のある週は木曜ロールを見送る(44.7% 対 64.9%、n38)。日付は会合の結果の発表日。一覧が切れたら足す(切れた後は見送らない)。
BOJ_DAYS = ("2026-12-18", "2027-01-22", "2027-03-18", "2027-04-28", "2027-06-11", "2027-07-22", "2027-09-22", "2027-10-29", "2027-12-17")
def boj_week(day):
    m = day - dt.timedelta(days=day.weekday()); return any((m + dt.timedelta(days=i)).isoformat() in BOJ_DAYS for i in range(5))

def roll_time(day_jst):
    """その JST の日に来る「NY 水曜 17:00 + ROLL_DELAY_MIN 分」(JST)。無ければ None。"""
    for back in (0, 1):
        nyd = day_jst - dt.timedelta(days=back)
        if nyd.weekday() != 2: continue
        t = dt.datetime(nyd.year, nyd.month, nyd.day, 17, ROLL_DELAY_MIN, tzinfo=dt.timezone(dt.timedelta(hours=-4 if us_dst(nyd) else -5))).astimezone(JST)
        if t.date() == day_jst: return t
    return None

def legs_on(day):
    out = []
    if day.weekday() in (1, 2, 3, 4):
        for l in NIGHT:
            if l.get("winter") and us_dst(day - dt.timedelta(days=1)): continue   # v0.7: 冬だけの脚(NY の日付 = JST の前日で判定)
            out.append(dict(l, t=dt.datetime(day.year, day.month, day.day, *l["hm"], tzinfo=JST)))
    if day.weekday() == 0:
        for l in MONDAY: out.append(dict(l, t=dt.datetime(day.year, day.month, day.day, *l["hm"], tzinfo=JST)))
    rt = roll_time(day)
    if ROLL_ON and rt and not boj_week(day): out.append(dict(id="ROLL", sym="frxUSDJPY", ct="PUT", dur=60, cond=None, t=rt))
    r4 = roll4h_time(day)
    if r4 and (RATE_GAP >= ROLL4H_MIN_GAP if ROLL4H_OK is None else ROLL4H_OK): out.append(dict(id="ROLL4H", sym="frxUSDJPY", ct="PUT", dur=240, cond=None, rep=1, t=r4, before=540, no_opposite=True, min_ratio=ROLL4H_MIN_RATIO))
    if r4:   # v0.13: ほかの通貨(デモだけ)
        for lid, sym, ct, hi, lo in ROLL4H_MORE:
            try: on = (manual_gap(hi, lo) >= ROLL4H_MIN_GAP) if ROLL4H_MORE_OK is None else ROLL4H_MORE_OK.get(lid, False) is True
            except Exception: on = False
            if on: out.append(dict(id=lid, sym=sym, ct=ct, dur=240, cond=None, rep=1, t=r4, before=540, no_opposite=True, min_ratio=ROLL4H_MIN_RATIO))
    return sorted(out, key=lambda l: l["t"])

def due(now):
    return [l for d in (now.date(), now.date() + dt.timedelta(days=1)) for l in legs_on(d) if -WINDOW_AFTER_S <= (l["t"] - now).total_seconds() <= l.get("before", WINDOW_BEFORE_S)]

def rest(method, path, pat, app_id, body=None, timeout=20):
    req = urllib.request.Request(REST + path, method=method, data=(json.dumps(body).encode() if body is not None else None),
                                 headers={"Authorization": "Bearer " + pat, "Deriv-App-ID": str(app_id), "Content-Type": "application/json", "User-Agent": "chien-deriv/" + VERSION})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode() or "{}")
        except Exception: return e.code, {}
    except Exception as e: return None, {"error": repr(e)[:160]}

def pick_demo(accounts):
    """デモ口座だけを選ぶ。本口座は選ばない。"""
    for a in accounts or []:
        if str(a.get("account_type", "")).lower() == "demo" and str(a.get("status", "active")).lower() in ("active", "enabled", ""): return a
    return None

def pick_real(accounts):
    """本口座(デモでない・米ドル建て)だけを選ぶ。"""
    for a in accounts or []:
        if str(a.get("account_type", "")).lower() not in ("demo", "") and str(a.get("currency", "")).upper() == "USD" and str(a.get("status", "active")).lower() in ("active", "enabled", ""): return a
    return None
def ws_url_real(pat, app_id, rest=rest):
    st, j = rest("GET", "/trading/v1/options/accounts", pat, app_id)
    acc = pick_real((j or {}).get("data") if isinstance(j, dict) else None)
    if not acc: return None, None, f"本口座(米ドル建て)が見つからない(HTTP {st})"
    st, j = rest("POST", f"/trading/v1/options/accounts/{acc['account_id']}/otp", pat, app_id, {})
    url = ((j or {}).get("data") or {}).get("url") if isinstance(j, dict) else None
    if not url or "/ws/demo" in url: return None, acc, f"本口座の接続先が取れない(HTTP {st})"   # デモの接続先なら使わない
    return url, acc, None

def ws_url(pat, app_id, rest=rest):
    st, j = rest("GET", "/trading/v1/options/accounts", pat, app_id)
    acc = pick_demo((j or {}).get("data") if isinstance(j, dict) else None)
    if not acc: return None, None, f"デモ口座が見つからない(HTTP {st})"
    st, j = rest("POST", f"/trading/v1/options/accounts/{acc['account_id']}/otp", pat, app_id, {})
    url = ((j or {}).get("data") or {}).get("url") if isinstance(j, dict) else None
    if not url or "/ws/demo" not in url: return None, acc, f"デモ用の接続先が取れない(HTTP {st})"   # 本口座の接続先なら使わない
    return url, acc, None

class Log:
    def __init__(self, out): self.out = out; os.makedirs(out, exist_ok=True)
    def write(self, kind, frame):
        def go():
            with open(os.path.join(self.out, f"deriv_{dt.datetime.now(JST):%Y%m%d}.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"t_utc": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": kind, "frame": frame}, ensure_ascii=False) + "\n")
        try: again(go)
        except OSError as e: print("jsonl が書けない", repr(e)[:120])   # 記録の失敗で、買った後の csv の書き込みを止めない
        print(kind, json.dumps(frame, ensure_ascii=False)[:300])

def read_rows(out):
    p = os.path.join(out, "deriv_trades.csv")
    return list(csv.DictReader(open(p, encoding="utf-8-sig"))) if os.path.exists(p) else []
def write_rows(out, rows):
    p = os.path.join(out, "deriv_trades.csv"); tmp = f"{p}.{os.getpid()}.tmp"   # 起動ごとに別の名前(同時に書いても中身が混ざらない)
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); [w.writerow({k: r.get(k, "") for k in COLS}) for r in rows]
        f.flush()
        try: os.fsync(f.fileno())   # 停電で中身が空になるのを防ぐ(できない場所では、しないで続ける)
        except OSError: pass
    os.replace(tmp, p)
def again(fn, n=10, wait=0.2):
    """v0.17: Google ドライブや検査ソフトがファイルをつかんでいる間は、少し待ってやり直す(最大 約 2 秒)。"""
    for i in range(n):
        try: return fn()
        except OSError:
            if i == n - 1: raise
            time.sleep(wait)
def alone(out, fn):
    """読み直してから書き終わるまで、ほかの起動を待たせる(印 = deriv_trades.busy)。15 秒より古い印は、止まった起動の残りなので捨てる。10 秒待っても空かなければ、そのまま書く。"""
    p = os.path.join(out, "deriv_trades.busy"); end = time.time() + 10
    while True:
        try: os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)); break
        except OSError:
            if time.time() > end: return fn()
            try: os.remove(p) if time.time() - os.path.getmtime(p) > 15 else time.sleep(0.05)
            except OSError: time.sleep(0.05)
    try: return fn()
    finally:
        try: os.remove(p)
        except OSError: pass
def row_key(r): return (str(r.get("date")), str(r.get("leg")), str(r.get("t_buy_utc") or ""))
def put_row(out, row, key=None):
    """v0.17: csv を読み直して、1 行だけ足す(key があれば、その行を直す)。ほかの起動が足した行を消さない。書いた行の key を返す。"""
    def go():
        rows = read_rows(out); i = next((i for i in reversed(range(len(rows))) if key and row_key(rows[i]) == key), None)
        if i is None: rows.append(row)
        else: rows[i] = row
        write_rows(out, rows)
    again(lambda: alone(out, go)); return row_key(row)
def lock(out, day, leg):
    d = os.path.join(out, "locks"); os.makedirs(d, exist_ok=True)
    try: os.close(os.open(os.path.join(d, f"{day}_{leg}.lock"), os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return True
    except FileExistsError: return False

async def call(ws, body, timeout=20):
    await ws.send(json.dumps(body)); return json.loads(await asyncio.wait_for(ws.recv(), timeout))
async def candle_open(ws, sym, t):
    e = int(t.timestamp()); e -= e % 60
    h = await call(ws, {"ticks_history": sym, "start": e - 60, "end": e + 120, "style": "candles", "granularity": 60}); c = h.get("candles") or []
    for x in c:
        if x["epoch"] == e: return float(x["open"])
    return float(c[-1]["close"]) if c else None

async def buy_leg(ws, leg, out, log, now_fn=lambda: dt.datetime.now(UTC), sleep=asyncio.sleep, save=lambda row: None):
    day = str(leg["t"].date()); STAKE = float(leg.get("stake") or globals()["STAKE"]); row = {"date": day, "leg": leg["id"], "symbol": leg["sym"], "contract_type": leg["ct"], "duration_min": leg["dur"], "stake": STAKE}   # v0.9: 脚に額が付いていればそれを使う(本口座)
    wait = (leg["t"].astimezone(UTC) - now_fn()).total_seconds()
    if wait > 0: await sleep(wait + 1.0)
    if leg.get("cond") == "down4h":
        ref = await candle_open(ws, leg["sym"], leg["t"].astimezone(UTC) - dt.timedelta(hours=4)); row["ref_spot"] = ref
    par = {"amount": STAKE, "basis": "stake", "contract_type": leg["ct"], "currency": "USD", "underlying_symbol": leg["sym"], "duration": leg["dur"], "duration_unit": "m"}
    p = await call(ws, dict(par, proposal=1)); pr = p.get("proposal")
    if not pr: row.update(status="見送り", note="提示なし: " + json.dumps(p.get("error") or {}, ensure_ascii=False)[:120]); log.write("skip", row); return row
    ask = float(pr.get("ask_price") or STAKE); pay = float(pr.get("payout") or 0); ratio = round(pay / ask, 4) if ask else 0; row.update(payout=pay, ratio=ratio, spot=pr.get("spot"))
    if leg.get("cond") == "down4h" and not (row.get("ref_spot") and pr.get("spot") and float(pr["spot"]) < float(row["ref_spot"])):
        row.update(status="見送り", note="直前 4 時間に下げていない(または取得失敗)"); log.write("skip", row); return row
    mr = leg.get("min_ratio", MIN_RATIO)
    if ratio < mr or pay > MAX_PAYOUT + 0.01: row.update(status="見送り", note=f"倍率 {ratio}(下限 {mr})/ 払い戻し {pay}"); log.write("skip", row); return row
    if not lock(out, day, leg["id"]): row.update(status="見送り", note="今日は発注済み(lock)"); log.write("skip", row); return row
    row.update(t_buy_utc=now_fn().strftime("%Y-%m-%d %H:%M:%S"), status="送信中", note="返事を待っている")   # v0.17: 送る前に書く
    try: save(row)
    except Exception: os.remove(os.path.join(out, "locks", f"{day}_{leg['id']}.lock")); raise   # 書けない = 注文を出さない。印を戻す(後の起動がやり直せる・記録の無い印を残さない)
    try: b = await call(ws, {"buy": str(pr["id"]), "price": ask}); bb = b.get("buy")
    except Exception as e: row.update(status="不明", note="注文の返事が届かない(買えたか不明。業者の画面で確かめる): " + repr(e)[:80]); log.write("unknown", row); return row
    er = b.get("error")
    if not bb and (not er or str(er.get("code")) in ("WrongResponse", "InternalServerError", "RequestTimeout")): row.update(status="不明", note="注文の返事が注文の答えになっていない(買えたか不明。業者の画面で確かめる): " + json.dumps(b, ensure_ascii=False)[:80]); log.write("unknown", row); return row
    if not bb: row.update(status="拒否", t_buy_utc="", note=json.dumps(b.get("error") or {}, ensure_ascii=False)[:160]); log.write("reject", row); return row
    row.update(t_buy_utc=now_fn().strftime("%Y-%m-%d %H:%M:%S"), contract_id=bb.get("contract_id"), payout=bb.get("payout", pay), status="open", note=""); log.write("buy", row); return row

async def run_entries(url, legs, out, log, connect=None):
    import websockets
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None); rows = again(lambda: read_rows(out))
    async with (connect or websockets.connect)(url, ssl=ctx, open_timeout=20) as ws:
        for leg in legs:
            for k in range(leg.get("rep", REPEAT)):   # v0.6: 同じ脚を続けて買う(2 本目からは id に #2・#3 を付けて別の行にする)
                key = []   # v0.17: この脚の行を、その場で csv に書く(送る前に 1 回、返事の後に同じ行を直す)
                def save(r, key=key): key[:] = [put_row(out, r, key[0] if key else None)]   # 送る前に書けなければ例外 = 注文を出さない
                def keep(r, save=save):   # 終わった後の記録。書けなくても残りの脚は続ける(jsonl には残っている)
                    try: save(r)
                    except Exception as e: log.write("error", {"leg": r["leg"], "error": "記録が書けない: " + repr(e)[:160]})
                lk = leg if k == 0 else dict(leg, id=f"{leg['id']}#{k + 1}")
                op = opposite_open(rows, lk) if lk.get("no_opposite") else None
                if op:   # v0.11: 同じ通貨の逆向きが開いている朝は見送る(記録は残す)
                    row = {"date": str(lk["t"].date()), "leg": lk["id"], "symbol": lk["sym"], "contract_type": lk["ct"], "duration_min": lk["dur"], "stake": float(lk.get("stake") or STAKE), "status": "見送り", "note": f"逆向きの {op} が開いている"}
                    log.write("skip", row); rows.append(row); keep(row); break
                try: row = await buy_leg(ws, lk, out, log, save=save)
                except Exception as e:
                    log.write("error", {"leg": lk["id"], "error": repr(e)[:200]})
                    if isinstance(e, asyncio.TimeoutError): return 0   # 遅れて届く返事を次の脚の返事と取り違えないよう、この接続では続けない
                    break
                rows.append(row); keep(row)
                if row.get("status") == "不明": return 0   # 同じ理由
                if row.get("status") != "open": break   # 見送り・拒否・不明なら続きは買わない
    return 0

# v0.16(Q225 の (k6)・Q232): 決済の後に、契約ごとの建て値・判定値と時刻(業者の記録)を jsonl に残す(kind = contract)。公開の 1 秒ごとの値と突き合わせて、業者の値が正しいかを確かめるため。
#   記録だけで、発注と決済の結果は変えない(決済を書き終えてから読み、失敗しても続ける)。金額の欄は取らない。前の契約の分も、新しい順に 1 回 SPOT_BACKFILL 本まで読む。
SPOT_KEY = re.compile(r"spot|tick|_time|date_|barrier"); SPOT_BACKFILL = 30; SPOT_TIMEOUT_S = 90
def contract_spots(c): return {k: v for k, v in c.items() if SPOT_KEY.search(k) and isinstance(v, (int, float, str)) and not isinstance(v, bool)}
def spots_done(out):
    ids = set()
    for fn in os.listdir(out):
        if not re.fullmatch(r"deriv_\d{8}\.jsonl", fn): continue
        with open(os.path.join(out, fn), encoding="utf-8", errors="replace") as f:
            for ln in f:
                if '"kind": "contract"' not in ln: continue
                try: ids.add(str(json.loads(ln)["frame"]["contract_id"]))
                except Exception: continue
    return ids
async def record_spots(ws, out, rows, log):
    done = spots_done(out); todo = [r for r in reversed(rows) if r.get("status") in ("won", "lost") and r.get("contract_id") and str(r["contract_id"]) not in done][:SPOT_BACKFILL]
    for r in todo:
        j = await call(ws, {"proposal_open_contract": 1, "contract_id": int(r["contract_id"])}); e = j.get("error") or {}
        if e.get("code") == "RateLimit": break   # 次の決済の時に続きから
        got = contract_spots(j.get("proposal_open_contract") or {}) or {"error": str(e.get("code") or "建て値・判定値の欄が無い")[:80]}
        log.write("contract", dict({"contract_id": str(r["contract_id"]), "leg": r.get("leg"), "date": r.get("date")}, **got))

def bought_in_log(out):
    """jsonl の buy の記録: (日付, 脚) → 行。同じ日・同じ脚は印(lock)で 1 回しか買わないので、1 つに決まる。"""
    got = {}
    for fn in sorted(f for f in os.listdir(out) if re.fullmatch(r"deriv_\d{8}\.jsonl", f)):
        with open(os.path.join(out, fn), encoding="utf-8", errors="replace") as f:
            for ln in f:
                try: r = json.loads(ln)["frame"] if '"kind": "buy"' in ln else {}
                except Exception: continue
                if r.get("contract_id"): got[(str(r.get("date")), str(r.get("leg")))] = r
    return got
async def run_settle(url, out, log, connect=None):
    import websockets
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None); rows = again(lambda: read_rows(out)); got = {}
    if any(r.get("status") == "送信中" for r in rows):   # 買えた後の書き込みに失敗した行を、契約番号つきに直す(買った時刻は行のまま = 今まさに買っている起動が同じ行を直せる)
        old = bought_in_log(out)
        def fix():
            rows = read_rows(out)
            for r in rows:
                b = old.get((str(r.get("date")), str(r.get("leg"))))
                if r.get("status") == "送信中" and b: r.update({k: b.get(k, "") for k in ("payout", "contract_id", "status", "note")})
            write_rows(out, rows); return rows
        rows = again(lambda: alone(out, fix))
    async with (connect or websockets.connect)(url, ssl=ctx, open_timeout=20) as ws:
        for r in rows:
            if r.get("status") != "open" or not r.get("contract_id"): continue
            try: cid = int(r["contract_id"])
            except ValueError: log.write("error", {"date": r.get("date"), "leg": r.get("leg"), "error": "契約番号が読めない(この行は決済できない): " + str(r["contract_id"])[:40]}); continue
            j = await call(ws, {"proposal_open_contract": 1, "contract_id": cid}); c = j.get("proposal_open_contract") or {}
            if c.get("status") in ("won", "lost", "sold", "cancelled"): got[str(r["contract_id"])] = (c["status"], c.get("profit", ""))
        bal = (await call(ws, {"balance": 1})).get("balance") or {}
        try: log.write("limits", (await call(ws, {"get_limits": 1})))   # v0.6: 口座の上限(持てる本数・払い戻しの合計など)が読めれば記録する。読めなくても続ける
        except Exception as e: log.write("limits", {"error": repr(e)[:160]})
        def put():   # v0.17: 書く直前に読み直し、決済した行だけを直す(業者に聞いている間にほかの起動が足した行を消さない)
            rows = read_rows(out)
            for r in rows:
                if r.get("status") == "open" and str(r.get("contract_id")) in got: r["status"], r["profit"] = got[str(r["contract_id"])]
            write_rows(out, rows); return rows
        rows = again(lambda: alone(out, put))   # v0.16: 決済の結果を先に書き終えてから、記録だけの読み取りをする(書くのはここの 1 回だけ。読んでいる間にほかの処理が足した行を上書きしない)
        try: await asyncio.wait_for(record_spots(ws, out, rows, log), SPOT_TIMEOUT_S)
        except Exception as e: log.write("contract_error", {"error": repr(e)[:160]})
    done = [r for r in rows if r.get("status") in ("won", "lost")]
    log.write("settle", dict({"version": VERSION, "new": len(got), "at_risk": at_risk(rows), "unknown": sum(r.get("status") in ("送信中", "不明") for r in rows), "won": sum(r["status"] == "won" for r in done), "lost": sum(r["status"] == "lost" for r in done), "balance": bal.get("balance")}, **dd_state(rows))); return 0

OUT_NOW = []
def main(argv=None):
    """途中で落ちた時も、理由を jsonl に残してから落ちる(見張りが拾えるように)。"""
    OUT_NOW.clear()
    try: return run_main(argv)
    except Exception as e:
        if OUT_NOW: Log(OUT_NOW[0]).write("error", "途中で落ちた: " + repr(e)[:200])
        raise
def run_main(argv=None):
    ap = argparse.ArgumentParser(); [ap.add_argument(f, action="store_true") for f in ("--check", "--plan", "--run", "--settle")]
    ap.add_argument("--out", default=os.path.join(os.environ.get("THEOPTION_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"), "deriv")); a = ap.parse_args(argv)
    now = dt.datetime.now(JST); cfg = load_cfg(); bad = cfg_problem(cfg); real = None if bad else real_mode(cfg, now.date())
    if real or bad: a.out = a.out.rstrip("/\\") + "_real"   # v0.9: 本口座の記録はデモと分ける
    if bad:   # v0.17: 本口座のつもりの設定が壊れている時に、知らせずにデモで動かない
        msg = "設定の不備で止めた(本口座でもデモでも買わない): " + bad; print(msg) if a.plan else Log(a.out).write("error", msg); return 5
    if not a.plan: OUT_NOW.append(a.out)
    global ROLL4H_OK   # v0.12: 読めた金利差で ROLL4H を出すかを決める。何が起きても発注は止めない(None = 手で書いた値で判定)
    global ROLL4H_MORE_OK
    try: ROLL4H_OK = roll4h_gate(a.out, now.date())
    except Exception: ROLL4H_OK = None
    try: ROLL4H_MORE_OK = {lid: pair_gate(a.out, now.date(), hi, lo, ROLL4H_ADJ[lid]) for lid, _, _, hi, lo in ROLL4H_MORE}
    except Exception: ROLL4H_MORE_OK = None
    if a.plan:
        print(f"Deriv v{VERSION}")
        if real: print(f"本口座: 1 本 {real['stake']} USD、全部負けると落ち込みが {real['max_dd']} USD(賭け金 {real['max_dd'] / real['stake']:.1f} 本ぶん)を超える所で止める")
        elif cfg.get("account") == "real": print(f"本口座の設定は正しい: {cfg['start']} から本口座(1 本 {float(cfg['stake'])} USD、止める線 {float(cfg['max_dd'])} USD = 賭け金 {float(cfg['max_dd']) / float(cfg['stake']):.1f} 本ぶん)。それまではデモ")
        for d in (now.date(), now.date() + dt.timedelta(days=1)):
            for l in (x for x in legs_on(d) if not real or x["id"] in REAL_LEGS): print(f"{l['t']:%m/%d %H:%M} {l['id']} {l['sym']} {l['ct']} {l['dur']}分 条件={l.get('cond') or 'なし'} 賭け金 {real['stake'] if real else STAKE} USD({'本口座' if real else 'デモ'})")
        return 0
    pat = os.environ.get("DERIV_PAT", "").strip(); app = os.environ.get("DERIV_APP_ID", "").strip(); log = Log(a.out)
    if not pat or not app: log.write("error", "DERIV_PAT / DERIV_APP_ID が無い"); return 2
    legs = due(now) if a.run else []
    if real: legs = [dict(l, stake=real["stake"], rep=1) for l in legs if l["id"] in REAL_LEGS]
    if a.run and not legs: log.write("idle", "この時刻の脚は無い"); return 0
    if real:
        if a.run:
            rows = again(lambda: read_rows(a.out)); miss = unrecorded(a.out, rows); rows += [{"status": "不明", "stake": real["stake"]}] * len(miss)
            if miss: log.write("error", {"error": "発注の印があるのに記録(csv)に行が無い。失うかもしれない額に数える", "locks": miss[-20:], "n": len(miss)})
            n = room(rows, real["stake"], real["max_dd"])   # v0.17: まだ決まっていない分と、これから買う分が全部負けても、線をこえない本数まで
            if n < len(legs):
                log.write("stop", dict(dd_state(rows), at_risk=at_risk(rows), max_dd=real["max_dd"], skipped=[l["id"] for l in legs[n:]], note="全部負けると落ち込みが上限を超えるので発注しない")); legs = legs[:n]
                if not legs: return 4
    url, acc, err = ws_url_real(pat, app) if real else ws_url(pat, app)
    if err: log.write("error", err); return 3
    if a.check: log.write("check", {"account_type": acc.get("account_type"), "currency": acc.get("currency"), ("balance" if real else "demo_balance"): acc.get("balance"), "ws": "real" if real else "demo", "stake": real["stake"] if real else STAKE}); return 0
    if a.settle:
        rc = asyncio.run(run_settle(url, a.out, log))
        try: update_rate_gap(a.out, log, now.date())   # v0.12: 決済の後に金利差を読む(失敗しても決済の結果は変えない)
        except Exception as e: log.write("rate_gap", {"error": repr(e)[:160]})
        return rc
    if a.run: return asyncio.run(run_entries(url, legs, a.out, log))
    ap.print_help(); return 0
if __name__ == "__main__": sys.exit(main())
