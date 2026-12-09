"""IG 証券 2 時間物の 2 候補を、毎朝 Dukascopy のティック(中値)で紙上記録する。発注はしない。
  R05: 冬 05:00 → 07:00 JST(NY 15:00 → 17:00)。直前 4 時間に下げた通貨だけ HIGH。USDJPY・AUDJPY・GBPJPY。
  R07: 冬 07:00 → 09:00 JST(NY 17:00 → 19:00)。直前 4 時間に USDJPY が上げた日だけ LOW。ゴトー日は印を付ける(見送り候補)。
IG の回号は NY 時間で固定と仮定(IG の回答は米国の夏時間)。英国と米国の夏時間がずれる週は note に「ずれ週」。
価格 = その時刻以前の最後のティックの中値(bid と ask の平均)。同値は負け。
使い方: python3 -I ig_forward.py [JST の日付 YYYY-MM-DD ...]   引数なし = 直近 7 日のうち未記録の火〜金を埋める。
出力: 同じフォルダの forward_log.csv(既にある行は書き換えない)。
"""
import sys, os, csv, lzma, struct, time, calendar, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
NY, JST, LON, UTC = ZoneInfo("America/New_York"), ZoneInfo("Asia/Tokyo"), ZoneInfo("Europe/London"), dt.timezone.utc
HERE = os.path.dirname(os.path.abspath(__file__)); LOG = os.path.join(HERE, "forward_log.csv")
COLS = ["jst_date", "round", "pair", "start_jst", "end_jst", "prev4h", "start", "end", "signal", "side", "result", "pips", "gotobi", "note", "recorded_utc"]
_cache = {}

def ticks(pair, hour_utc):
    """その 1 時間のティック [(datetime, mid)]。Dukascopy の月は 0 始まり。"""
    key = (pair, hour_utc)
    if key in _cache: return _cache[key]
    url = "https://datafeed.dukascopy.com/datafeed/%s/%04d/%02d/%02d/%02dh_ticks.bi5" % (pair, hour_utc.year, hour_utc.month - 1, hour_utc.day, hour_utc.hour)
    raw = None
    for i in range(12):
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read(); break
        except urllib.error.HTTPError as e:
            if e.code == 404: raw = b""; break
            time.sleep(min(60, 5 + 2 ** i))
        except Exception:
            time.sleep(min(60, 5 + 2 ** i))
    if raw is None: raise RuntimeError("取得失敗 " + url)
    out = []
    if raw:
        data = lzma.decompress(raw)
        div = 1000.0 if pair.endswith("JPY") else 100000.0
        for off in range(0, len(data), 20):
            ms, ask, bid, _, _ = struct.unpack(">IIIff", data[off:off + 20])
            out.append((hour_utc + dt.timedelta(milliseconds=ms), (ask + bid) / 2 / div))
    _cache[key] = out
    return out

def price_at(pair, t):
    """t(aware)以前の最後のティック。3 時間までさかのぼる。"""
    t = t.astimezone(UTC); h = t.replace(minute=0, second=0, microsecond=0)
    for k in range(4):
        hh = h - dt.timedelta(hours=k)
        v = [p for (x, p) in ticks(pair, hh) if x < t]
        if v: return v[-1]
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
        sig = (a > q) if cond_up else (a < q)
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
    for rnd, lab in (("R05", "05:00 の回 HIGH"), ("R07", "07:00 の回 USDJPY LOW(ゴトー日以外)")):
        t = [r for r in rows if r["round"] == rnd and r["result"] in ("win", "lose") and not (rnd == "R07" and r["gotobi"] == "1")]
        w = sum(r["result"] == "win" for r in t)
        print("累計 %s: %d 勝 %d 敗%s" % (lab, w, len(t) - w, " (%.1f%%)" % (100 * w / len(t)) if t else ""))
    print("新しい行:", len(new))

if __name__ == "__main__":
    main()
