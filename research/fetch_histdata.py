# -*- coding: utf-8 -*-
"""docs/244 Q371(工学・2026-12-27): HistData.com の無料の 1 分足(ASCII・売値)を銘柄・年(今年は月)ごとに取得し、1 時間足にまとめる。
取得したファイルは research/data_hist15/histdata_raw/<SYM>_<YYYY>.zip(今年は <SYM>_<YYYY><MM>.zip)。data*/ は git 管理外。
時刻は米東部の現地時刻(夏時間あり)→ UTC に直す(Q331 の照合で確かめた変換)。
使い方: cd research && python3 fetch_histdata.py USDSGD SGDJPY [--from 2010] [--to 2026]   出力: data_hist15/<SYM>_h1_hd.csv.gz
相手のサーバーに負担を掛けないよう、1 件ごとに間隔を空ける。失敗した年・月は飛ばして一覧に出す(やり直しは同じコマンドで、取得済みは飛ばす)。"""
import os, re, sys, time, zipfile, subprocess
import pandas as pd
ROOT = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(ROOT, "data_hist15", "histdata_raw"); os.makedirs(RAW, exist_ok=True)
BASE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes"; PAUSE = 4.0
def _curl(args, out=None):
    cmd = ["curl", "-s", "-m", "120", "-w", "%{http_code}"] + args + (["-o", out] if out else ["-o", "/dev/null"]); return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
def fetch_one(sym, year, month=None):
    """1 件を取得。戻り値: 'have' / 'ok' / 失敗の理由。"""
    tag = f"{year}" if month is None else f"{year}{month:02d}"; dst = os.path.join(RAW, f"{sym}_{tag}.zip")
    if os.path.exists(dst) and os.path.getsize(dst) > 1000: return "have"
    page = f"{BASE}/{sym.lower()}/{year}" + ("" if month is None else f"/{month}"); tmp = dst + ".html"; code = _curl([page], tmp)
    if code != "200": return f"page {code}"
    html = open(tmp, encoding="utf-8", errors="replace").read(); os.remove(tmp); f = dict(re.findall(r'<input type="hidden" name="(\w+)" id="\w+" value="([^"]*)"', html))
    if not f.get("tk"): return "no token(この年・月は無い)"
    data = "&".join(f"{k}={f[k]}" for k in ("tk", "date", "datemonth", "platform", "timeframe", "fxpair")); time.sleep(1.0)
    code = _curl(["-e", page, "-d", data, "https://www.histdata.com/get.php"], dst)
    if code != "200" or not zipfile.is_zipfile(dst):
        if os.path.exists(dst): os.remove(dst)
        return f"get {code}"
    return "ok"
def read_zip(path):
    z = zipfile.ZipFile(path); n = [x for x in z.namelist() if x.endswith(".csv")][0]
    d = pd.read_csv(z.open(n), sep=";", header=None, names=["ts", "open", "high", "low", "close", "v"]); lt = pd.to_datetime(d.ts, format="%Y%m%d %H%M%S")
    # 時計の切り替え日は年で違う(docs/615 §4): 2010・2011・2016 は米国の日、2026 は欧州の日。週明け(日曜)の最初の足が NY 17 時でなく 16 時になっていれば欧州の日と読む
    g = lt[lt.diff() > pd.Timedelta(hours=30)]; eu = lt.iloc[0].year >= 2026 or bool(((g.dt.dayofweek == 6) & (g.dt.hour == 16)).any())
    lt, tz = (lt + pd.Timedelta(hours=7), "Europe/Athens") if eu else (lt, "America/New_York")
    d["t"] = lt.dt.tz_localize(tz, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC").dt.tz_localize(None); return d.dropna(subset=["t"])
def build_hourly(sym):
    parts = [read_zip(os.path.join(RAW, f)) for f in sorted(os.listdir(RAW)) if f.startswith(sym + "_") and f.endswith(".zip")]
    d = pd.concat(parts).drop_duplicates("t").set_index("t").sort_index(); h = d.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna(); h["volume"] = (h.high > h.low).astype(float); h.index.name = "t"
    out = os.path.join(ROOT, "data_hist15", f"{sym}_h1_hd.csv.gz"); h.to_csv(out, compression="gzip"); return h, out
if __name__ == "__main__":
    a = sys.argv[1:]; y0 = int(a[a.index("--from") + 1]) if "--from" in a else 2010; y1 = int(a[a.index("--to") + 1]) if "--to" in a else 2026; syms = [x.upper() for x in a if not x.startswith("--") and not x.isdigit()]
    for sym in syms:
        log = []
        for y in range(y0, y1 + 1):
            r = fetch_one(sym, y); log.append((str(y), r))
            if r not in ("have",): time.sleep(PAUSE)
            if r.startswith("no token") or r.startswith("get"):                       # 年のファイルが無い(今年など)→ 月ごと
                for m in range(1, 13):
                    r2 = fetch_one(sym, y, m); log.append((f"{y}-{m:02d}", r2))
                    if r2 not in ("have",): time.sleep(PAUSE)
        h, out = build_hourly(sym); print(sym, "取得:", {k: v for k, v in log if v not in ("have", "ok")} or "すべて取得", "|", len(h), "本", h.index.min(), "〜", h.index.max(), "→", os.path.relpath(out, ROOT), flush=True)
