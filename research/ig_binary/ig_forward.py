"""IG 証券 2 時間物の 2 候補を、毎朝 Dukascopy の 1 分足(中値)で紙上記録する。発注はしない。
  R05: 冬 05:00 → 07:00 JST(NY 15:00 → 17:00)。直前 4 時間に下げた通貨だけ HIGH。USDJPY・AUDJPY・GBPJPY。
  R07: 冬 07:00 → 09:00 JST(NY 17:00 → 19:00)。直前 4 時間に USDJPY が上げた日だけ LOW。ゴトー日は印を付ける(見送り候補)。
  R07G: 同じ回の GBPJPY。直前 1 時間(06:00 → 07:00)に上げ、その上げ幅が直前 60 回の中央値より大きい日だけ LOW。
        上げ幅の履歴は gbpjpy_1h_moves.csv(NY の日付, 対数の値動きの絶対値)。prev4h の列には 06:00 の値を入れる。
  R07W: 木曜(JST)だけ。同じ回の USDJPY・GBPJPY・AUDJPY を合図なしで LOW(プロップの水曜ロールの形、金利差の門 2.0pp)。
  R07U: 同じ回の GBPUSD。直前 1 時間に下げ、その下げ幅が直前 60 回の中央値より大きい日だけ HIGH(同値は HIGH の勝ち)。履歴は gbpusd_1h_moves.csv。
IG の回号は NY 時間で固定と仮定(IG の回答は米国の夏時間)。英国と米国の夏時間がずれる週は note に「ずれ週」。
価格 = その時刻の直前 1 分足の終値の中値(bid と ask の平均)。1 通貨 1 日 2 ファイル(bid・ask)で済み、取ったものは cache/ に残す。同値は負け。
使い方: python3 -I ig_forward.py [JST の日付 YYYY-MM-DD ...]   引数なし = 直近 7 日のうち未記録の火〜金を埋める。
出力: 同じフォルダの forward_log.csv(既にある行は書き換えない)。
"""
import sys, os, csv, lzma, struct, time, calendar, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
NY, JST, LON, UTC = ZoneInfo("America/New_York"), ZoneInfo("Asia/Tokyo"), ZoneInfo("Europe/London"), dt.timezone.utc
HERE = os.path.dirname(os.path.abspath(__file__)); LOG = os.path.join(HERE, "forward_log.csv"); 
COLS = ["jst_date", "round", "pair", "start_jst", "end_jst", "prev4h", "start", "end", "signal", "side", "result", "pips", "gotobi", "note", "recorded_utc"]
CACHE = os.path.join(HERE, "cache"); os.makedirs(CACHE, exist_ok=True)
_cache = {}; _blocked = []

def fetch(url, name):
    """1 ファイルを取る。取れたものは cache/ に残し、次からは取りに行かない。
    配信元の制限(429)に当たったら、その実行ではそれ以上取りに行かない(次回に回す)。"""
    path = os.path.join(CACHE, name)
    if os.path.exists(path): return open(path, "rb").read()
    if _blocked: raise RuntimeError("この実行では取得を中止済み")
    for i, wait in enumerate((0, 30, 90, 180)):
        time.sleep(wait or 2)
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
            open(path, "wb").write(raw); return raw
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except Exception:
            pass
    _blocked.append(url); raise RuntimeError("取得失敗 " + url)

def candles(pair, day):
    """UTC の 1 日分の 1 分足の終値の中値 {分の開始 datetime: mid}。Dukascopy の月は 0 始まり。"""
    key = (pair, day)
    if key in _cache: return _cache[key]
    div = 1000.0 if pair.endswith("JPY") else 100000.0
    side = {}
    for s in ("BID", "ASK"):
        url = "https://datafeed.dukascopy.com/datafeed/%s/%04d/%02d/%02d/%s_candles_min_1.bi5" % (pair, day.year, day.month - 1, day.day, s)
        raw = fetch(url, "%s_%s_%s.bi5" % (pair, day.isoformat(), s))
        d = {}
        if raw:
            data = lzma.decompress(raw)
            base = dt.datetime(day.year, day.month, day.day, tzinfo=UTC)
            for off in range(0, len(data), 24):
                sec, o, c, lo, hi, vol = struct.unpack(">IIIIIf", data[off:off + 24])
                if vol > 0: d[base + dt.timedelta(seconds=sec)] = c / div
        side[s] = d
    out = {k: (side["BID"][k] + side["ASK"][k]) / 2 for k in side["BID"] if k in side["ASK"]}
    _cache[key] = out
    return out

def price_at(pair, t):
    """t(aware)直前の 1 分足の終値の中値。取引のない分は 3 時間までさかのぼる。"""
    t = t.astimezone(UTC).replace(second=0, microsecond=0)
    for k in range(1, 181):
        m = t - dt.timedelta(minutes=k)
        v = candles(pair, m.date()).get(m)
        if v is not None: return v
    return None

def gotobi(d):
    last = calendar.monthrange(d.year, d.month)[1]; s = set()
    for t in (5, 10, 15, 20, 25, last):
        x = dt.date(d.year, d.month, t)
        while x.weekday() >= 5: x -= dt.timedelta(days=1)
        s.add(x)
    return d in s

def dst_mismatch(t):
    return bool(t.astimezone(NY).dst()) != bool(t.astimezone(LON).dst())

def moves(path):
    return [(r[0], float(r[1])) for r in csv.reader(open(path, encoding="utf-8")) if r and r[0][:1].isdigit()]

def record_big(jd, nyd, now, rnd, pair, side):
    """直前 1 時間の値動きが直近 60 回の中央値より大きい日の型(R07G = GBPJPY 上げ → LOW、R07U = GBPUSD 下げ → HIGH)。価格が取れなければ na。"""
    import math, statistics
    path = os.path.join(HERE, pair.lower() + "_1h_moves.csv"); pip = 0.01 if pair.endswith("JPY") else 0.0001; nd = 3 if pip == 0.01 else 5
    s = dt.datetime(nyd.year, nyd.month, nyd.day, 17, tzinfo=NY); e = s + dt.timedelta(hours=2)
    r = dict(jst_date=str(jd), round=rnd, pair=pair, start_jst="07:00", end_jst="09:00", prev4h="", start="", end="",
             gotobi="1" if gotobi(jd) else "0", recorded_utc=now, signal="na", side="", result="na", pips="", note="価格なし")
    try:
        q, a, b = price_at(pair, s - dt.timedelta(hours=1)), price_at(pair, s), price_at(pair, e)
    except RuntimeError as ex:
        print(ex); return r
    if None in (q, a, b): return r
    mv = moves(path); prev = [v for (d, v) in mv if d < str(nyd)][-60:]
    if len(prev) < 60: r["note"] = "履歴不足"; return r
    x = math.log(a / q); med = statistics.median(prev)
    if str(nyd) not in {d for d, _ in mv}:
        mv.append((str(nyd), abs(x))); mv.sort()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["ny_date", "abs_log_move_1h"]); w.writerows((d, "%.7f" % v) for d, v in mv)
    sig = ((x > 0) if side == "LOW" else (x < 0)) and abs(x) > med
    r.update(prev4h="%.*f" % (nd, q), start="%.*f" % (nd, a), end="%.*f" % (nd, b), signal="1" if sig else "0", side=side if sig else "",
             note=("ずれ週 " if dst_mismatch(s) else "") + "1時間 %+.1f pip(基準 %.1f)" % ((a - q) / pip, (math.exp(med) - 1) * a / pip))
    if sig:
        win = (b < a) if side == "LOW" else (b >= a)
        r["result"] = "win" if win else "lose"; r["pips"] = "%.1f" % ((a - b) / pip * (1 if side == "LOW" else -1))
    else: r["result"] = "見送り"
    return r

# R07W の対象(政策金利の差が 2.0pp 以上の通貨。2026-11 時点: USDJPY 2.75・GBPJPY 2.75・AUDJPY 3.60。EURJPY 1.25 は対象外)。金利が変わったら見直す
ROLL_OPEN = ("USDJPY", "GBPJPY", "AUDJPY")

def record(jd):
    """JST の日付 jd(火〜金)の 2 候補の行を返す。"""
    if jd.weekday() not in (1, 2, 3, 4): return []
    nyd = jd - dt.timedelta(days=1)
    rows = []; now = dt.datetime.now(UTC).strftime("%Y-%m-%d %H:%M")
    def mk(rnd, pair, s, e, side_if, cond_up):
        try:
            q, a, b = price_at(pair, s - dt.timedelta(hours=4)), price_at(pair, s), price_at(pair, e)
        except RuntimeError as ex:
            print(ex); q = a = b = None
        note = "ずれ週" if dst_mismatch(s) else ""
        r = dict(jst_date=str(jd), round=rnd, pair=pair, start_jst=s.astimezone(JST).strftime("%H:%M"), end_jst=e.astimezone(JST).strftime("%H:%M"),
                 prev4h="" if q is None else "%.3f" % q, start="" if a is None else "%.3f" % a, end="" if b is None else "%.3f" % b,
                 gotobi="1" if (rnd == "R07" and gotobi(jd)) else "0", recorded_utc=now)
        if None in (q, a, b):
            r.update(signal="na", side="", result="na", pips="", note=(note + " 価格なし").strip()); return r
        sig = True if cond_up is None else ((a > q) if cond_up else (a < q))
        r["signal"] = "1" if sig else "0"
        r["side"] = side_if if sig else ""
        if sig:
            win = (b > a) if side_if == "HIGH" else (b < a)
            r["result"] = "win" if win else "lose"
            r["pips"] = "%.1f" % ((b - a) * 100 * (1 if side_if == "HIGH" else -1))
        else:
            r["result"] = "見送り"; r["pips"] = ""
        r["note"] = note
        return r
    s05 = dt.datetime(nyd.year, nyd.month, nyd.day, 15, tzinfo=NY)
    for p in ("USDJPY", "AUDJPY", "GBPJPY"):
        rows.append(mk("R05", p, s05, s05 + dt.timedelta(hours=2), "HIGH", cond_up=False))
    s07 = dt.datetime(nyd.year, nyd.month, nyd.day, 17, tzinfo=NY)
    rows.append(mk("R07", "USDJPY", s07, s07 + dt.timedelta(hours=2), "LOW", cond_up=True))
    rows.append(record_big(jd, nyd, now, "R07G", "GBPJPY", "LOW"))
    rows.append(record_big(jd, nyd, now, "R07U", "GBPUSD", "HIGH"))
    if jd.weekday() == 3:   # R07W: NY 水曜の日替わり(スワップ 3 日分)の後。金利差 2.0pp 以上の円の通貨を、合図なしで LOW
        for p in ROLL_OPEN: rows.append(mk("R07W", p, s07, s07 + dt.timedelta(hours=2), "LOW", cond_up=None))
    return rows

def main():
    have = set()
    if os.path.exists(LOG):
        for r in csv.DictReader(open(LOG, encoding="utf-8")): have.add((r["jst_date"], r["round"], r["pair"]))
    today = dt.datetime.now(JST).date()
    dates = [dt.date.fromisoformat(x) for x in sys.argv[1:]] or [today - dt.timedelta(days=k) for k in range(7, -1, -1)]
    new = []
    for d in dates:
        # 判定(09:00 JST)から 1 時間以上たった日だけ
        if dt.datetime(d.year, d.month, d.day, 10, tzinfo=JST) > dt.datetime.now(JST): continue
        for r in record(d):
            if (r["jst_date"], r["round"], r["pair"]) not in have and r["result"] != "na": new.append(r)
            elif r["result"] == "na" and (r["jst_date"], r["round"], r["pair"]) not in have:
                print("価格なし(後で再実行):", r["jst_date"], r["round"], r["pair"])
    exists = os.path.exists(LOG)
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if not exists: w.writeheader()
        for r in new: w.writerow(r)
    for r in new:
        print(r["jst_date"], r["round"], r["pair"], r["start_jst"] + "→" + r["end_jst"], "合図" if r["signal"] == "1" else "なし", r["side"], r["result"], r["pips"], "ゴトー日" if r["gotobi"] == "1" else "", r["note"])
    # 累計
    rows = list(csv.DictReader(open(LOG, encoding="utf-8"))) if os.path.exists(LOG) else []
    for rnd, lab in (("R05", "05:00 の回 HIGH"), ("R07", "07:00 の回 USDJPY LOW(ゴトー日以外)"), ("R07G", "07:00 の回 GBPJPY LOW(ゴトー日以外)"), ("R07U", "07:00 の回 GBPUSD HIGH"), ("R07W", "木曜 07:00 の回 ロール LOW")):
        t = [r for r in rows if r["round"] == rnd and r["result"] in ("win", "lose") and not (rnd in ("R07", "R07G") and r["gotobi"] == "1")]
        w = sum(r["result"] == "win" for r in t)
        print("累計 %s: %d 勝 %d 敗%s" % (lab, w, len(t) - w, " (%.1f%%)" % (100 * w / len(t)) if t else ""))
    print("新しい行:", len(new))

if __name__ == "__main__":
    main()
