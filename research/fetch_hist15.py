# -*- coding: utf-8 -*-
"""docs/244 Q389(工学・2027-01-02): 2010〜2016 年の円クロスの 1 時間足のもと(data_hist15/)を、公開の無料データから取り直す。入れ物が替わると消えるので、1 コマンドで戻せるようにした(約 5 分)。
取得元 = HistData.com(1 分足・2010・2011・照合用の 2016)と FXCM の公開 1 時間足(2012〜2016・週次ファイル)。Q331(docs/572)と同じ取り方。
名乗りは curl の既定のまま。403 / 429(断られた)ならそこで止める。1 件ごとに間隔を空け、取得済みは飛ばす。
使い方: cd research && python3 fetch_hist15.py   → 続けて python3 -W ignore queue/q331_fx_hist15.py build(照合と継ぎ足し。results/q331_check.csv は件数が変わるので git checkout で戻す)
確かめ方: queue/q331_fx_hist15.py run のあと git diff に results/q331_* が出なければ、前回と同じデータ。"""
import os, sys, time, subprocess
from concurrent.futures import ThreadPoolExecutor
import fetch_histdata as fh
ROOT = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(ROOT, "data_hist15", "fxcm_raw"); SYMS = ("GBPJPY", "EURJPY", "AUDJPY", "USDJPY", "CADJPY")
def fxcm(sym, years=range(2012, 2017)):
    ok = have = 0; miss = []
    for y in years:
        for w in range(1, 54):
            dst = os.path.join(RAW, f"{sym}_{y}_{w}.csv.gz")
            if os.path.exists(dst) and os.path.getsize(dst) > 200: have += 1; continue
            for _ in range(3):
                c = subprocess.run(["curl", "-s", "-m", "30", "-w", "%{http_code}", "-o", dst, f"https://candledata.fxcorporate.com/H1/{sym}/{y}/{w}.csv.gz"], capture_output=True, text=True).stdout.strip()
                if c in ("200", "403", "404", "429"): break
                time.sleep(2)
            if c == "200": ok += 1
            else:
                if os.path.exists(dst): os.remove(dst)
                miss.append((y, w, c))
                if c in ("403", "429"): return f"FXCM {sym}: 断られた({c})ので止めた・取得 {ok}"
            time.sleep(0.1)
    return f"FXCM {sym}: 取得 {ok}・取得済み {have}・無し {miss}"
def histdata():
    out = {}
    for s in SYMS:
        for y in (2010, 2011, 2016):
            r = fh.fetch_one(s, y); out[f"{s} {y}"] = r
            if r != "have": time.sleep(fh.PAUSE)
    return f"HistData: {out}"
if __name__ == "__main__":
    os.makedirs(RAW, exist_ok=True)
    with ThreadPoolExecutor(6) as ex:                                         # 取得元ごとに 1 銘柄 1 本ずつ(HistData は全体で 1 本)
        for f in [ex.submit(histdata)] + [ex.submit(fxcm, s) for s in SYMS]: print(f.result(), flush=True)
