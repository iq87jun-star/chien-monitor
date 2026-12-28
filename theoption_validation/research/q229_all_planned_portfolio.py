"""Q229: 採用が決まった脚と、条件つきで採用予定の脚を全部足した全体を、最大の落ち込みで大きさをそろえた時の成績(診断。登録文 = ideas.csv の Q229)。
足す順: (1) ザオプション = 2027 年始からの本番の形(仲値だけ 30 万円版の額のまま、ほかは 50 万円版。落ち込みで半分にする決まり込み)→ (2) + Deriv 本口座の 7 本(ここまでが決定済み)
 → (3) + ロール(7 通貨、金利差 2.0 以上の週の NY 水曜だけ)→ (4) + 仲値の下を Deriv 16 分で(Q223)→ (5) + 月曜 10:00 の AUDUSD(1H の上)。
1 日 = UTC の日付(その日の仲値 → その夜の脚)。Deriv は 1 本 28 USD、1 USD = 160 円、倍率は低い水準(4 時間 1.819・2 時間以下 1.786・ロールと 16 分 1.785)。(5) は夜の EURJPY と同じ額、倍率 1.90。
使い方: python3 -I -B q229_all_planned_portfolio.py <FXCM(2016〜)> <FXCM(2012〜2016)> <to_live.py の場所> <q125 キャッシュ> <q204> <q207> <q208> <q209 EJ キャッシュ> <q223 のキャッシュ pickle> <出力 json(公開しない)> [now]
金額は画面と出力 json にだけ出す(リポジトリには置かない)。
"""
import sys, os, io, csv, gzip, glob, json, contextlib, collections, datetime as dt
import numpy as np
sys.dont_write_bytecode = True
F1, F0, OPS, QC, C204, C207, C208, CEJ, C223, OUT = sys.argv[1:11]; NOW = sys.argv[11:] == ["now"]   # now = ザオプションを今の 30 万円版(全部 1.34)のままにした別の形(登録の後に足した並べるだけの数字)
RES = os.path.dirname(os.path.abspath(__file__)); CAL = os.path.join(RES, "calendars"); GSPC = os.path.join(CAL, "gspc_daily.json")
D0, D1 = dt.date(2012, 1, 2), dt.date(2026, 8, 28); DAY = dt.timedelta(days=1); USD = 28 * 160.0
def run(name, args, cut=None, sub=()):
    p = os.path.join(RES, name); src = open(p, encoding="utf-8").read(); src = src[:src.index(cut)] if cut else src
    for a, b in sub: assert src.count(a) == 1, a; src = src.replace(a, b)
    env = {"__file__": p, "__name__": "part"}; keep = sys.argv; sys.argv = [name] + args
    with contextlib.redirect_stdout(io.StringIO()): exec(compile(src, name, "exec"), env)
    sys.argv = keep; return env
BETS = []      # (層, 群, 日, 額, 勝ち, 取り分)
# (1) ザオプション。q126 の add を、1 本ずつ残す形に差し替えて q185 を動かす
q126 = open(os.path.join(RES, "q126_15y_portfolio.py"), encoding="utf-8").read(); LOG = []
ORIG = "def add(g,ds,stake,w,po): C[g][ds]+=stake*(po-1) if w else -stake"; assert q126.count(ORIG) == 1
import builtins; builtins.LOG229 = LOG; builtins.ORIG229 = ORIG
e = run("q185_v161_leg_by_leg.py", [F1, F0, QC, GSPC, GSPC, OPS], '\nprint("== 群ごと',
        [('exec(src[:src.index("PER=((")])', 'src=src.replace(ORIG229,ORIG229+"; LOG229.append((g,ds,stake,bool(w),po))"); exec(src[:src.index("PER=((")])')])
OFF = {"月曜", "EURGBP", "AUDJPY02 それ以外"}; NK, V50 = 1.34 / 2.67, (1.34 if NOW else 2.23) / 2.67
for g, ds, st, w, po in LOG:
    if g not in OFF: BETS.append((1, g, dt.date.fromisoformat(ds), st * (NK if g == "仲値" else V50), w, po - 1))
for k in ("EU00", "EU02", "EU05", "GB00", "GB02", "GB05"):
    for ds, v in e["C"]["候補 " + k].items(): BETS.append((1, k, dt.date.fromisoformat(ds), 16700 * V50, v > 0, 0.95))
chk = collections.defaultdict(float)
for l, g, d, st, w, p in BETS: chk[g] += st * p if w else -st
for g in chk:
    ref = sum(e["C"].get(g, e["C"].get("候補 " + g)).values()) * (NK if g == "仲値" else V50); assert abs(chk[g] - ref) < 1, (g, chk[g], ref)
# (2)(3) Deriv の 7 本とロール(q209)。q209 の日付は JST なので 1 日戻して夜の始まる日にそろえる
q = run("q209_portfolio_all_rolls.py", [C204, C207, C208, CEJ, os.path.join(CAL, "policy_rates.json"), os.path.join(CAL, "policy_rates_chf_nzd_cad.json"), "160"], "\nA=dt.date(2012,1,1)")
for k, (_, _, _, du, g) in q["SEVEN"].items():
    for j, w in g.items(): BETS.append((2, k, j - DAY, USD, bool(w), 0.819 if du == 240 else 0.786))
for p, g in q["R"].items():
    for j, w in g.items(): BETS.append((3, "ロール " + p, j - DAY, USD, bool(w), 0.785))
# (4) Q223
q = run("q223_deriv16_nakane_put.py", [F1, F0, OPS, GSPC, C223], "\nGd_all = ")
for r in q["G"]: BETS.append((4, "仲値16 " + r["p"], r["D"], USD, bool(r["win"]), 0.785))
# (5) 月曜 10:00 JST(01:00 UTC)の AUDUSD の上、60 分
bar = {}
for folder in (F0, F1):
    for f in glob.glob(os.path.join(folder, "AUDUSD_*.csv.gz")):
        for x in csv.reader(gzip.open(f, "rt")):
            if x and x[0][11:16] in ("01:00", "02:00"): bar[x[0][:16]] = round((float(x[1]) + float(x[5])) / 2, 5)
d = D0
while d <= D1:
    a, b = (bar.get(d.strftime("%m/%d/%Y ") + h) for h in ("01:00", "02:00"))
    if a and b: BETS.append((5, "月曜 AUDUSD", d, 16700 * V50, b > a, 0.90))
    d += 7 * DAY
BETS = [b for b in BETS if D0 <= b[2] <= D1]
days = [D0 + DAY * i for i in range((D1 - D0).days + 1)]; ix = {d: i for i, d in enumerate(days)}; N = len(days); YR = N / 365.25
L = np.array([b[0] for b in BETS]); I = np.array([ix[b[2]] for b in BETS]); ST = np.array([b[3] for b in BETS]); WN = np.array([b[4] for b in BETS]); PY = np.array([b[5] for b in BETS]); GR = np.array([b[1] for b in BETS])
HALF, REST = (163200.0, 81600.0) if NOW else (272000.0, 136000.0)
def rule(x):      # 紙の上(等倍)の累計で判断、翌日から半分。ザオプションの分だけに当てる(q185 と同じ)
    c = pk = 0.0; h = False; o = np.empty(len(x))
    for i, v in enumerate(x): o[i] = v * (0.5 if h else 1.0); c += v; pk = max(pk, c); q_ = pk - c; h = True if q_ > HALF else False if q_ <= REST else h
    return o
def daily(win, top):
    v = np.where(win, ST * PY, -ST); t = np.bincount(I[L == 1], v[L == 1], N); m = (L > 1) & (L <= top); return t, np.bincount(I[m], v[m], N)
def dd(x): c = np.concatenate([[0.0], np.cumsum(x)]); return float((np.maximum.accumulate(c) - c).max())
def tot(win, top, use=True): t, o = daily(win, top); return (rule(t) if use else t) + o
SI = {y: ix[dt.date(y, 1, 1)] for y in (2020, 2023)}; NAMES = {1: "ザオプションだけ", 2: "+ Deriv 7 本(決定済み)", 3: "+ ロール", 4: "+ 仲値 16 分", 5: "+ 月曜 AUDUSD(全部)"}
def boot(win, top, n=2000, wk=13, seed=229):
    t, o = daily(win, top); rng = np.random.default_rng(seed); W = N // 7; s = rng.integers(0, W - wk + 1, size=(n, W // wk)); out = []
    for r in s: k = np.concatenate([np.arange(a * 7, (a + wk) * 7) for a in r]); out.append(dd(rule(t[k]) + o[k]))
    return np.percentile(out, [50, 95])
R = {"bets": {}, "forms": {}}; M = lambda v: v / 1e4
print("脚ごと: 群 | 層 | 本 | 勝率 | 年の利益(万円、縮める前)")
for g in dict.fromkeys(GR): m = GR == g; v = np.where(WN[m], ST[m] * PY[m], -ST[m]); R["bets"][g] = (int(L[m][0]), int(m.sum()), float(WN[m].mean()), M(v.sum() / YR)); print("  %-14s %d %5d %5.1f%% %6.1f" % (g, *R["bets"][g][:2], 100 * R["bets"][g][2], R["bets"][g][3]))
print("\n予定の額のまま / 過去の最大の落ち込みを 30 万円に / 入れ替え(13 週ごと 2,000 通り)の 95% 点を 30 万円に(万円)")
for top in range(1, 6):
    x = tot(WN, top); y = x.sum() / YR; d_ = dd(x); b50, b95 = boot(WN, top); k = 3e5 / d_; kb = 3e5 / b95; mon = collections.defaultdict(float); yy = collections.defaultdict(float)
    for dd_, v in zip(days, x): mon[(dd_.year, dd_.month)] += v; yy[dd_.year] += v
    raw = tot(WN, top, False); p20 = x[SI[2020]:].sum() / ((N - SI[2020]) / 365.25); p23 = x[SI[2023]:].sum() / ((N - SI[2023]) / 365.25)
    R["forms"][top] = dict(name=NAMES[top], year=M(y), dd=M(d_), dd_norule=M(dd(raw)), year_norule=M(raw.sum() / YR), b50=M(b50), b95=M(b95), k=k, year30=M(y * k), kb=kb, year30b=M(y * kb), y20=M(p20 * k), y23=M(p23 * k), worst_day=M(x.min() * k), worst_month=M(min(mon.values()) * k), neg_month=float(np.mean([v < 0 for v in mon.values()])), years={a: M(v * k) for a, v in yy.items()})
    f = R["forms"][top]; print(" %-24s 予定の額 年 %.0f・落ち込み %.0f(決まりなし %.0f・%.0f)入れ替え 50/95%% %.0f/%.0f | そろえた倍率 %.2f 年 %.0f(2020〜 %.0f・2023〜 %.0f)最悪の日 %.1f・月 %.1f 負けの月 %.0f%% | 95%%でそろえた倍率 %.2f 年 %.0f" % (f["name"], f["year"], f["dd"], f["year_norule"], f["dd_norule"], f["b50"], f["b95"], k, f["year30"], f["y20"], f["y23"], f["worst_day"], f["worst_month"], 100 * f["neg_month"], kb, f["year30b"]))
    print("     年ごと(30 万円にそろえた):", " ".join("%d:%+.0f" % (a, v) for a, v in f["years"].items()))
print("\n勝率を割り引く(全部の脚。勝ちを同じ割合だけランダムに負けへ、200 通りの中央。落ち込みはそのつど 30 万円にそろえ直す)")
for top in (1, 2, 5):
    for pt in (0.02, 0.03, 0.04, 0.05):
        rng = np.random.default_rng(int(pt * 1000)); a = []
        for _ in range(200):
            w = WN & (rng.random(len(WN)) >= pt / WN.mean()); x = tot(w, top); a.append((x.sum() / YR, dd(x), x.sum() / YR * 3e5 / dd(x)))
        a = np.median(np.array(a), axis=0); R["forms"][top]["cut%d" % round(pt * 100)] = [float(M(v)) for v in a]; print("  %-24s −%dpt: 予定の額 年 %.0f・落ち込み %.0f → 30 万円にそろえて 年 %.0f" % (NAMES[top], round(pt * 100), M(a[0]), M(a[1]), M(a[2])))
json.dump(R, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
