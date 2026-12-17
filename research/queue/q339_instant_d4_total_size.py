# -*- coding: utf-8 -*-
"""docs/244 Q339(I-32・セル 3・2026-12-18 登録): Instant を 4 銘柄に分けた形(D4・銘柄ごとに休む)で、合計の大きさを × 1.25 / 1.5 / 2.0 に上げた場合。
模型 = Q337(q337 の前半をそのまま使う)。基準 = いまの配備(GBPJPY 3.222 + R4)。
判定: 出せる大きさ = 3 期間とも止まる ≤ 基準 + 2 かつ ②① の届く ≥ 基準 − 3 の最大。提案は D4 × 1.0 より ②① の届くまでの週が両方とも短い型だけ。
使い方: cd research && python3 -W ignore queue/q339_instant_d4_total_size.py <累積セル数>   出力: results/q339_instant_d4_total_size.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); cum = int(sys.argv[1]); sys.argv = [sys.argv[0], "0"]
src = open(os.path.join(HERE, "q337_instant_split_crosses_with_pause.py"), encoding="utf-8").read().split("\nFORMS = (")[0]
ns = {"__name__": "q337_head", "__file__": os.path.join(HERE, "q337_instant_split_crosses_with_pause.py")}; exec(compile(src, "q337_head", "exec"), ns)
pd, inst, WINS, ORDER = ns["pd"], ns["inst"], ns["WINS"], ns["ORDER"]
FORMS = [("基準 GBPJPY 3.222 + R4(いま)", {"GBPJPY": 3.222}, 0, 0.0), ("参考 D4 × 1.0(各 0.8055)", {s: 0.8055 for s in ORDER}, 0, 1.0)] + [(f"D4 × {f:g}(各 {0.8055 * f:.3f})", {s: 0.8055 * f for s in ORDER}, 1, f) for f in (1.25, 1.5, 2.0)]
rows = []
for nm, W, cells, f in FORMS:
    r = dict(form=nm, cells=cells, f=f)
    for k, a, b in WINS:
        o = inst(W, a, b); r.update({f"stop_{k}": o["stop"], f"reach_{k}": o["reach"], f"und_{k}": o["und"], f"weeks_{k}": o["weeks"], f"capped_{k}": o["capped"]})
    rows.append(r); print(r, flush=True)
D = pd.DataFrame(rows); b = D.iloc[0]; d1 = D.iloc[1]
assert (b.stop_W3, b.stop_W2, b.stop_W1, b.reach_W3, b.reach_W2, b.reach_W1) == (45.2, 55.3, 3.1, 3.3, 42.7, 96.9), b.to_dict()
assert (d1.stop_W3, d1.stop_W2, d1.stop_W1, d1.reach_W2, d1.reach_W1) == (43.0, 1.2, 0.0, 56.1, 100.0), d1.to_dict(); print("照合 OK(Q337 の表)")
D["fits"] = [bool(r.cells == 1 and all(r[f"stop_{k}"] <= b[f"stop_{k}"] + 2.0 for k in ("W3", "W2", "W1")) and all(r[f"reach_{k}"] >= b[f"reach_{k}"] - 3.0 for k in ("W2", "W1"))) for _, r in D.iterrows()]
D["faster"] = [bool(r.cells == 1 and all(r[f"weeks_{k}"] is not None and r[f"weeks_{k}"] < d1[f"weeks_{k}"] for k in ("W2", "W1"))) for _, r in D.iterrows()]
D.to_csv("results/q339_instant_d4_total_size.csv", index=False)
print(D[["form", "stop_W3", "reach_W3", "stop_W2", "reach_W2", "und_W2", "weeks_W2", "stop_W1", "reach_W1", "weeks_W1", "capped_W1", "fits", "faster"]].to_string(index=False))
ok = D[D.fits]; best = ok.sort_values("f").iloc[-1] if len(ok) else None
print("出せる大きさ:", (best.form if best is not None else "D4 のままが上限(収まる型なし)"), "・提案の候補:", (best.form if best is not None and best.faster else "なし"), "・セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))
