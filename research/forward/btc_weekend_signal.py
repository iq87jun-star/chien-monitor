# -*- coding: utf-8 -*-
"""docs/519 §8(2026-11-24 登録): 週末の BTC の騰落を月曜の建ての前に記録する(紙の上の記録・EA は変えない)。
定義は Q282(docs/524)と同じ: 金曜の終値 → 日曜の終値(日足・UTC 0 時区切り)の騰落を、直前 52 週の週末の騰落の標準偏差で割った z。
取得元: 2026-11-30〜12-28 の 5 週は Yahoo、2027-01-04 の週から Kraken の公開 API(§8.2)。記録済みの行は書き換えない。
帯: z ≥ +2 =「見送り相当(BTC)」/ +1 ≤ z < +2 =「注意」/ z ≤ −2 =「下げた週」/ それ以外 =「通常」。
使い方: cd research && python3 -W ignore forward/btc_weekend_signal.py [--dry] [YYYY-MM-DD(月曜)]   既定 = 直近の月曜。--dry は表示だけで、CSV に足さない。
出力: forward/btc_weekend_log.csv に 1 行足す(同じ週の行が既にあれば足さない)。"""
import os, sys, csv, json, time, datetime as dt, urllib.request, urllib.error
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
LOG = os.path.join(HERE, "btc_weekend_log.csv"); COLS = ["week_monday", "checked_at_utc", "fri_close", "sun_close", "weekend_ret_pct", "z", "band", "note"]
KRAKEN = "https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1440"        # 公開 API・鍵なし・直近 720 日の日足(UTC 0 時区切り・最後の 1 本は進行中の日)
def series():
    """金曜・日曜の終値のもとになる日足。2027-01-04 の週から Kraken(ユーザー「Krakenに切替」・docs/519 §8.2)。標準の名乗りのまま取り、断られたら止まる(取れない週の行は足さない)。"""
    err = None
    for k in range(2):
        try:
            with urllib.request.urlopen(KRAKEN, timeout=30) as r: j = json.loads(r.read())
            if j.get("error"): err = ", ".join(j["error"]); break                  # 取引所からの断り・回数の上限 → 回避せず止まる
            bars = next(v for name, v in j["result"].items() if name != "last")
            c = pd.Series([float(b[4]) for b in bars], index=pd.to_datetime([int(b[0]) for b in bars], unit="s").normalize()); c = c[~c.index.duplicated(keep="last")].sort_index()
            d = os.path.join(ROOT, "data_live"); os.makedirs(d, exist_ok=True); c.rename("close").rename_axis("date").to_csv(os.path.join(d, "BTCUSD_kraken.csv"))   # 手元の控え(保存庫には入れない・Yahoo の BTCUSD_rf.csv は触らない)
            return c
        except urllib.error.HTTPError as e:
            err = f"http {e.code}"
            if e.code < 500: break                                                 # 断り(403・429 など)→ やり直さない
        except Exception as e: err = f"{type(e).__name__}: {str(e)[:80]}"
        if k == 0: time.sleep(20)                                                  # 一時的な不通だけ、1 回だけやり直す
    print(f"BTC の日足が取れない(Kraken・{err})。今週の行は足さない(後から埋めない)"); sys.exit(1)
def signal(c, monday):
    M = pd.date_range("2016-01-04", monday, freq="7D"); wr = pd.Series({d: (c.get(d - pd.Timedelta(days=1), float("nan")) / c.get(d - pd.Timedelta(days=3), float("nan")) - 1) for d in M}).dropna()
    z = wr / wr.rolling(52).std().shift(1); return wr, z
def band(z): return "見送り相当(BTC)" if z >= 2 else ("注意" if z >= 1 else ("下げた週" if z <= -2 else "通常"))
if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--dry"]; dry = "--dry" in sys.argv; now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    monday = pd.Timestamp(args[0]) if args else pd.Timestamp(now.date()) - pd.Timedelta(days=now.weekday()) + (pd.Timedelta(days=7) if now.weekday() == 6 else pd.Timedelta(0))
    c = series(); wr, z = signal(c, monday)
    if monday not in z.index or z[monday] != z[monday]: print(f"BTC の週末の値が取れない(月曜 {monday.date()}・データの最終日 {c.index[-1].date()})"); sys.exit(1)
    fri = float(c[monday - pd.Timedelta(days=3)]); sun = float(c[monday - pd.Timedelta(days=1)]); zz = float(z[monday]); row = [str(monday.date()), now.strftime("%Y-%m-%d %H:%M:%S"), round(fri, 1), round(sun, 1), round(float(wr[monday]) * 100, 2), round(zz, 2), band(zz), "取得元 Kraken" + ("・日曜の終値は確認時点の値" if now < monday.to_pydatetime() else "")]
    print(f"週末の BTC: 金曜 {fri:,.0f} → 日曜 {sun:,.0f}({wr[monday] * 100:+.2f}%)・z {zz:+.2f}・{band(zz)}(月曜 {monday.date()} の週)")
    print("直近 6 週:", [(str(d.date()), round(float(v), 2)) for d, v in z.dropna().tail(6).items()])
    if dry: sys.exit(0)
    have = set()
    if os.path.exists(LOG):
        with open(LOG, encoding="utf-8") as f: have = {r["week_monday"] for r in csv.DictReader(f)}
    else:
        with open(LOG, "w", encoding="utf-8", newline="") as f: csv.writer(f).writerow(COLS)
    if str(monday.date()) in have: print("この週の行は記録済み(足さない)")
    else:
        with open(LOG, "a", encoding="utf-8", newline="") as f: csv.writer(f).writerow(row)
        print("記録した:", LOG)
