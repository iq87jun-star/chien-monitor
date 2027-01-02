# -*- coding: utf-8 -*-
"""docs/244 Q342(I-35・セル 2・2026-12-20 登録): Instant で、VIX による決済の切り替え(静かな週は同日 20 UTC に決済)を外した場合。
模型 = Q337(q337 の前半を使い、決済の式だけを切り替えられるようにする)。「なし」= 常に 24 時間後に決済。休む印も同じ形の紙の成績で数え直す。
型: G = GBPJPY 3.222 + R4 / D = D4(4 銘柄 各 0.8055)+ R4。判定: なしが改善 = 3 期間とも止まる ≤ あり + 2・②① の届く ≥ あり − 3・どれかで止まる −5 以上。
使い方: cd research && python3 -W ignore queue/q342_instant_without_vix_exit_switch.py <累積セル数>   出力: results/q342_instant_without_vix_exit_switch.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); cum = int(sys.argv[1])
src = open(os.path.join(HERE, "q337_instant_split_crosses_with_pause.py"), encoding="utf-8").read().split("\nFORMS = (")[0]
a = 'te = d + pd.Timedelta(hours=20) if not hot else t + pd.Timedelta(hours=24)'; assert src.count(a) == 1
src = src.replace(a, 'te = d + pd.Timedelta(hours=20) if (E1 and not hot) else t + pd.Timedelta(hours=24)')
a = 'chk = q331.shots(s); assert'; assert src.count(a) == 1; src = src.replace(a, 'chk = q331.shots(s, e1=E1); assert')
def load(e1):
    sys.argv = [sys.argv[0], "0"]; ns = {"__name__": "q337_head", "__file__": os.path.join(HERE, "q337_instant_split_crosses_with_pause.py"), "E1": e1}; exec(compile(src, "q337_head", "exec"), ns); return ns
rows = []
for e1 in (True, False):
    ns = load(e1); pd, inst, WINS, ORDER = ns["pd"], ns["inst"], ns["WINS"], ns["ORDER"]
    for tag, W in (("G GBPJPY 3.222 + R4", {"GBPJPY": 3.222}), ("D D4 各 0.8055 + R4", {s: 0.8055 for s in ORDER})):
        r = dict(form=tag, switch="あり" if e1 else "なし", cells=0 if e1 else 1)
        for k, a_, b_ in WINS:
            o = inst(W, a_, b_); r.update({f"stop_{k}": o["stop"], f"reach_{k}": o["reach"], f"und_{k}": o["und"], f"weeks_{k}": o["weeks"], f"capped_{k}": o["capped"]})
        rows.append(r); print(r, flush=True)
    print("建てた週の割合 %(③ / ② / ①)切り替え", "あり" if e1 else "なし", {s: [round(float(ns["FG"][s][(ns["DATES"] >= a_) & (ns["DATES"] <= b_)].mean()) * 100) for k, a_, b_ in WINS] for s in ORDER}, flush=True)
D = pd.DataFrame(rows)
g = D[(D.form.str.startswith("G")) & (D.switch == "あり")].iloc[0]; d4 = D[(D.form.str.startswith("D")) & (D.switch == "あり")].iloc[0]
assert (g.stop_W3, g.stop_W2, g.stop_W1, g.reach_W3, g.reach_W2, g.reach_W1) == (45.2, 55.3, 3.1, 3.3, 42.7, 96.9), g.to_dict()
assert (d4.stop_W3, d4.stop_W2, d4.stop_W1, d4.reach_W3, d4.reach_W2, d4.reach_W1) == (43.0, 1.2, 0.0, 0.0, 56.1, 100.0), d4.to_dict(); print("照合 OK(Q337 の表)")
V = []
for _, r in D.iterrows():
    if r.switch == "あり": V.append("基準"); continue
    b = D[(D.form == r.form) & (D.switch == "あり")].iloc[0]
    ok = all(r[f"stop_{k}"] <= b[f"stop_{k}"] + 2.0 for k in ("W3", "W2", "W1")) and all(r[f"reach_{k}"] >= b[f"reach_{k}"] - 3.0 for k in ("W2", "W1")) and any(r[f"stop_{k}"] <= b[f"stop_{k}"] - 5.0 for k in ("W3", "W2", "W1"))
    V.append("改善" if ok else "いまのまま")
D["verdict"] = V; D.to_csv("results/q342_instant_without_vix_exit_switch.csv", index=False)
print(D[["form", "switch", "verdict", "stop_W3", "reach_W3", "und_W3", "stop_W2", "reach_W2", "und_W2", "weeks_W2", "stop_W1", "reach_W1", "weeks_W1", "capped_W1"]].to_string(index=False))
print("セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))
