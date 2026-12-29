"""Q231 の検算の続き(登録の後に足した): 研究の模型の「落ち込みで半分」が、本番の to_live.py の動きと合うかを確かめる。
模型 = 1 日の終わりに累計と最高値を進め、翌日から半分。本番 = 毎朝の取り込み(--settle)で、判定の順に 1 本ずつ進め、次の発注から半分。
 (1) 15 年の賭けの並びを、本番の関数(dd_mult / dd_note_trade / dd_update。状態のファイルの読み書きも本番のまま)で 1 日ずつ動かす。
 (2) 同じ 1 年の経路(q231_two_broker_patterns.py の draw)で、2 つの進め方を比べる。形は「1.00 だけ」。
同じ時刻に判定される本の順番は業者しだいなので、くじで決める(9 通り)。出すのは比と割合だけ(金額は出さない)。発注・設定には触らない。
使い方: python3 -I -B q231_live_rule_check.py <to_live.py の場所> <賭けの一覧の CSV(q231_two_broker_patterns.py と同じ)> <空の作業フォルダ>    約 7 分"""
import sys, os, csv, shutil, random, datetime as dt
import numpy as np
sys.dont_write_bytecode = True; OPS, BETS, OUT = sys.argv[1:4]; sys.path.insert(0, OPS)
assert not os.path.isdir(OUT) or not os.listdir(OUT), "作業フォルダが空でない(中身を消すことになるので止める): " + OUT
import to_live as T
H, R = float(T.DD_HALF_AT), float(T.DD_RESTORE_AT); assert (T.STAKE_SCALE, H, R) == (1.34, 163200.0, 81600.0), "今の額の線ではない(版が変わった)"
T.DD_START = "2000-01-01T00:00:00"      # 数え始めの日だけ昔にする(決まりと線はそのまま)
class Quiet: write = say = staticmethod(lambda *a: None)
AT = {"仲値": "01:10", "月末の直前 3": "16:00", "月末 USDCHF": "16:00", "月末の直後": "17:00"}      # 判定の時刻(UTC)。ほかの脚は 21:00
step = lambda c, pk, h: (True if pk - c > H else False if pk - c <= R else h)
# ---------- (1) 15 年の並び
D0 = dt.date(2012, 1, 2); N = (dt.date(2026, 8, 28) - D0).days + 1; DAYS = [(D0 + dt.timedelta(days=i)).isoformat() for i in range(N)]; BY = {d: [] for d in DAYS}
for r in csv.DictReader(open(BETS, encoding="utf-8")):
    if r["layer"] == "1": BY[r["date"]].append((r["group"], float(r["stake_yen"]), r["win"] == "1", float(r["payout_minus_1"])))
def fall(x): c = np.concatenate([[0.0], np.cumsum(x)]); return (np.maximum.accumulate(c) - c).max()
def model():
    c = pk = 0.0; h = False; o = []; f = []
    for d in DAYS: v = sum(s * p if w else -s for _, s, w, p in BY[d]); f.append(h); o.append(v * (.5 if h else 1)); c += v; pk = max(pk, c); h = step(c, pk, h)
    return np.array(o), np.array(f)
def live(seed):
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT); g = random.Random(seed); o = []; f = []; n = 0
    for d in DAYS:
        m = T.dd_mult(OUT); f.append(m != 1.0); rows = []
        for k, s, w, p in BY[d]:
            n += 1; e = "%sT%s:00.000Z" % (d, AT.get(k, "21:00")); T.dd_note_trade(OUT, k, e, m)
            rows.append({"trade_action_id": n, "status": "Closed", "start_time": d + "T00:55:00.000Z", "expiration_time": e, "amount": s * m, "income": s * m * (1 + p) if w else 0.0, "contract": k})
        g.shuffle(rows); o.append(sum(r["income"] - r["amount"] for r in rows))
        if rows: T.dd_update(OUT, rows, Quiet)
    return np.array(o), np.array(f)
a, fa = model(); print("(1) 15 年の並び。模型 = 1")
for s in range(9): b, fb = live(s); print("  並び %d: 利益 %.3f、最大の落ち込み %.3f、半分の日 %.3f、模型と違う日 %.1f%%(本番だけ半分 %d 日・模型だけ半分 %d 日)" % (s, b.sum() / a.sum(), fall(b) / fall(a), fb.sum() / fa.sum(), 100 * (fa != fb).mean(), (fb & ~fa).sum(), (fa & ~fb).sum()), flush=True)
# ---------- (2) 1 年の経路
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "q231_two_broker_patterns.py"); src = open(p, encoding="utf-8").read(); keep, sys.argv = sys.argv, [p, BETS]; e = {"__file__": p, "__name__": "q231"}
exec(src[:src.index("# ---------- 過去の経路")], e); sys.argv = keep; NP = 4000; L, G, S, GAIN, WIN, Q = (e[k] for k in ("L", "G", "S", "GAIN", "WIN", "Q")); RANK = np.array([sorted({*AT.values(), "21:00"}).index(AT.get(g, "21:00")) for g in G])
def years(path, day, v, each):      # 経路 → 日 → 判定の時刻 → くじ の順に並んだ損益から、経路ごとの (利益, 最大の落ち込み)
    out = np.zeros((2, NP)); cur = None
    for q, d, x in zip(path, day, v):
        if (q, d) != cur:
            if cur is None or q != cur[0]:
                if cur: t += pay; top = max(top, t); out[:, cur[0]] = t, max(low, top - t)
                c = pk = t = top = low = pay = 0.0; h = False
            else:
                if not each: pk = max(pk, c); h = step(c, pk, h)
                t += pay; top = max(top, t); low = max(low, top - t); pay = 0.0
            cur = (q, d); half = h
        pay += .5 * x if half else x; c += x
        if each: pk = max(pk, c); h = step(c, pk, h)
    t += pay; top = max(top, t); out[:, cur[0]] = t, max(low, top - t); return out
Z = [[[], []] for _ in Q]
for s in range(5):
    bet, pos, u1, u2 = e["draw"](np.random.default_rng(e["SEED"] + s), NP); tie = np.random.default_rng(9000 + s).random(len(bet)); o = np.lexsort((tie, RANK[bet], pos // NP, pos % NP)); o = o[L[bet[o]] == 1]; b = bet[o]; path, day = (pos[o] % NP).tolist(), (pos[o] // NP).tolist()
    for k, q in enumerate(Q):
        v = np.where(WIN[b] & ((u2 if k == 3 else u1)[o] >= q[b]), GAIN[b], -S[b]).tolist()
        for each in (0, 1): Z[k][each].append(years(path, day, v, each))
print("(2) 1 年の経路 %d 本。左 = 模型、右 = 本番の進め方" % (5 * NP))
for k, w in enumerate(e["WORLDS"]):
    A, B = (np.concatenate(z, 1) for z in Z[k]); pc = lambda X: 100 * (X[1] > e["BUDGET"]).mean()
    print("  %s: 予算を超える年 %.1f%% → %.1f%%、利益の中央 1 → %s、落ち込みの 95%% 点 1 → %.3f" % (w, pc(A), pc(B), "(読まない)" if k == 4 else "%.3f" % (np.median(B[0]) / np.median(A[0])), np.percentile(B[1], 95) / np.percentile(A[1], 95)), flush=True)
