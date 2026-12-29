"""Q231: ザオプションと Deriv の大きさの組み合わせ(形)を、全体の落ち込みの予算 BUDGET 円に対して並べる(診断。登録文 = ideas.csv の Q231。合格・不合格は付けない)。
形「b + u」= ザオプションは仲値以外の脚を今の額の b 倍(仲値は今の額のまま)、Deriv は 7 本を 1 本 u ドル(0 = 使わない)。
 決まりは 2 つで、どちらも翌日から効く。ザオプション = q229 と同じ「半分」(縮める前の額の累計で見る。線は b 倍)。Deriv = 累計が最高値から賭け金 STOP 本ぶんを超えて下がったら、最後まで止める。
 過去の経路 = 2012-01-02〜2026-08-28 の 1 本。1 年の経路 = 13 週のかたまり 4 つを無作為につないだもの(勝ちを負けに替えるくじは、経路ごとに引き直す)。
 世界 = 過去どおり / 勝率 −2pt / −3pt(1 本ずつ別々)/ −3pt(同じ日・同じ層の勝ちをまとめて)/ 優位なし(どの脚も損益の見込みをちょうど 0 に。※登録の後に足した)。
使い方: python3 -I -B q231_two_broker_patterns.py <q229 と同じ引数。出力 json の場所は受け取るだけで、書かない> now
   または python3 -I -B q231_two_broker_patterns.py <賭けの一覧の CSV。列 = layer, group, factor, date, day_index, stake_yen, win, payout_minus_1>
金額は画面(確かめの行と 1 つめの表)にだけ出す。結果のファイルは書かない(q125 と q223 のキャッシュだけは、無ければ q229 と同じく、引数の場所に作られる)。2 つめの表は比だけ。
"""
import sys, os, csv, hashlib, datetime as dt
import numpy as np
BUDGET, YEN, STOP = 500000.0, 160.0, 33.2      # 全体の落ち込みの予算(円)、1 ドルの円、Deriv を止める線(賭け金の何本ぶんか)
HALF, REST = 163200.0, 81600.0                 # ザオプションの半分の決まりの線(b = 1 の時。q229 の now と同じ)
SEED, NSEED, PATHS = 231, 10, 4000             # 乱数の種(SEED から NSEED 個)と、種 1 つあたりの 1 年の経路の数(これで約 1 分)
FORMS = ["1.00 + 14", "1.00 + 0", "1.00 + 28", "0.85 + 14.5", "0.90 + 0", "1.15 + 0", "1.664 + 28"]; COMP = ["1.05 + 0", "1.10 + 0", "1.00 + 9.4"]      # 形と、見比べるための形
WORLDS = ["過去どおり", "−2pt", "−3pt", "−3pt(同じ日をまとめて)", "優位なし※"]
# ---------- 賭けの並び(層 1 = ザオプション、層 2 = Deriv の 7 本)。額は 0.01 円・取り分は 0.0001 で丸め、日付・層・脚の順に並べる(どちらの読み方でも同じ並びになる)
if len(sys.argv) == 2:
    with open(sys.argv[1], encoding="utf-8") as f: BETS = [(int(r["layer"]), r["group"], r["date"], float(r["stake_yen"]), r["win"] == "1", float(r["payout_minus_1"])) for r in csv.DictReader(f)]
else:
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "q229_all_planned_portfolio.py"); src = open(p, encoding="utf-8").read(); env = {"__file__": p, "__name__": "q229"}
    exec(src[:src.index('\nR = {"bets"')], env); assert env["NOW"], "最後の引数は now(ザオプションを今の額で)"
    BETS = [(l, g, d.isoformat(), round(s, 2), bool(w), round(r, 4)) for l, g, d, s, w, r in env["BETS"]]
BETS = sorted((b for b in BETS if b[0] < 3), key=lambda b: (b[2], b[0], b[1]))
D0, D1 = dt.date(2012, 1, 2), dt.date(2026, 8, 28); N = (D1 - D0).days + 1; YR = N / 365.25
L, G, _, S, WIN, PAY = (np.array(v) for v in zip(*BETS)); I = np.array([(dt.date.fromisoformat(b[2]) - D0).days for b in BETS])
S[L == 2] = 1.0; GAIN = S * PAY                # Deriv は賭け金 1 本を 1 と数える
KIND = np.where(L == 2, 2, np.where(G == "仲値", 0, 1)); FIRST = np.searchsorted(I, np.arange(N + 1))      # 0 仲値 / 1 ザオプションのほかの脚 / 2 Deriv。その日の最初の賭けの番号
# ---------- 世界ごとの、勝ちが負けに替わる確率(下げる pt ÷ 層の勝率)
def chance(k):
    q = np.zeros(len(L))
    for m in (L == 1, L == 2):
        if k < 4: q[m] = (0, .02, .03, .03)[k] / WIN[m].mean()
        else:                                  # ※登録の後に足した世界: 脚ごとに、損益の見込みがちょうど 0 になる確率
            for g in np.unique(G[m]): j = m & (G == g); q[j] = np.where(WIN, GAIN, -S)[j].sum() / (S + GAIN)[j & WIN].sum()
    assert q.min() >= 0; return q
Q = [chance(k) for k in range(5)]
# ---------- 経路と決まり(並びは 日 × 経路。91 = 13 週の日数、364 = その 4 つぶん)
def draw(g, n):      # 1 年の経路 n 本: 賭けの番号、置き場所、くじ(1 本ごと / 層と日ごと)。同じ週が 2 度出ても、くじは別
    a = 7 * g.integers(0, N // 7 - 12, 4 * n); m = FIRST[a + 91] - FIRST[a]; c = np.repeat(np.arange(4 * n), m)      # a = 始まりの日、c = かたまりの番号(経路 c // 4 の c % 4 番目)
    bet = np.arange(len(c)) + np.repeat(FIRST[a] - np.cumsum(m) + m, m); pos = (91 * (c % 4) + I[bet] - a[c]) * n + c // 4
    return bet, pos, g.random(len(c)), g.random((2, 364 * n))[L[bet] - 1, pos]
def daily(bet, pos, win, days, n): return np.bincount(KIND[bet] * days * n + pos, np.where(win, GAIN[bet], -S[bet]), 3 * days * n).reshape(3, days, n)      # 種類 × 日 × 経路の損益
def low(X): c = np.cumsum(X, 0); return np.maximum.accumulate(np.maximum(c, 0)) - c      # 日ごとの、最高値(始まりの 0 も入れる)からの落ち込み
def halved(X, b):      # ザオプションの半分の決まり(q229 の rule を経路ごとに。元の額の累計で見て翌日から)
    c = pk = np.zeros(X.shape[1]); h = c > 0; O = np.empty_like(X)
    for t, x in enumerate(X): O[t] = np.where(h, .5 * x, x); c = c + x; pk = np.maximum(pk, c); q = pk - c; h = (q > HALF * b) | (h & (q > REST * b))
    return O
def stopped(E):      # Deriv の止める決まり(線を超えた翌日から最後まで 0)
    off = np.maximum.accumulate(low(E) > STOP); return np.where(np.vstack([np.zeros((1, E.shape[1]), bool), off[:-1]]), 0.0, E)
def play(X, E, b, u): y = halved(X[0] + b * X[1], b); z = y + u * YEN * E; return z.sum(0), low(z).max(0), low(y).max(0)      # 利益、合わせた最大の落ち込み、ザオプションだけの最大の落ち込み
BU = [tuple(map(float, f.split(" + "))) for f in FORMS + COMP]; BASE = FORMS.index("1.00 + 0")
# ---------- 過去の経路
X = daily(np.arange(len(L)), I, WIN, N, 1); E = stopped(X[2]); P = np.array([play(X, E, b, u) for b, u in BU])[:, :, 0]
PAST = np.array([P[:, 0] / YR, P[:, 2], [STOP * u * YEN for _, u in BU], P[:, 1]])      # 年の利益、ザオプションの落ち込み、Deriv の止める線、合わせた落ち込み
# ---------- 1 年の経路(同じかたまり・同じくじを、全部の世界と形に使う)
def stat(Z): p, d = Z[:, 0], Z[:, 1]; return [np.median(p, 1), np.percentile(d, 95, 1), 100 * (d > BUDGET).mean(1), 100 * (p < 0).mean(1)]
SIM = [[] for _ in WORLDS]
for s in range(NSEED):
    bet, pos, u1, u2 = draw(np.random.default_rng(SEED + s), PATHS)
    for k, q in enumerate(Q): Y = daily(bet, pos, WIN[bet] & ((u2 if k == 3 else u1) >= q[bet]), 364, PATHS); F = stopped(Y[2]); SIM[k].append(np.array([play(Y, F, b, u)[:2] for b, u in BU]))
ALL = np.array([stat(np.concatenate(z, 2)) for z in SIM]); ONE = np.array([[stat(z[s]) for z in SIM] for s in range(NSEED)])      # 世界 × 4 つの数字 × 形(全部まとめて / 種ごと)
# ---------- 表
def man(A): return A / np.array([1e4, 1e4, 1, 1])[:, None]
def ratio(A): return np.stack([A[..., 0, :] / A[..., 0, [BASE]], A[..., 1, :] / BUDGET, A[..., 2, :], A[..., 3, :]], -2)
def table(title, past, f, d):
    A, e = f(ALL), f(ONE).std(0, ddof=1).max(-1) / NSEED ** .5; j = lambda v, w: " / ".join("%.*f" % (w, x) for x in v); print("\n== %s\n1 年の列の「/」の順 = %s(※登録の後に足した。どの脚も損益の見込みがちょうど 0)" % (title, " / ".join(WORLDS)))
    print("| 形 | 過去: 年の利益 | 過去: ザオプションの落ち込み | Deriv の止める線 | 過去: 合わせた落ち込み | 1 年の利益の中央 | 1 年の落ち込みの 95% 点 | 落ち込みが予算を超える年 % | 負けの年 % |\n" + "|---" * 9 + "|")
    for i, nm in enumerate(FORMS + [c + "(見比べ)" for c in COMP]): print("| %s | %s | %s |" % (nm, " | ".join("%.*f" % (d, v) for v in past[:, i]), " | ".join(j(A[:, r, i], d if r < 2 else 1) for r in range(4))))
    print("| くじのぶれ(標準誤差、形の中の最大) | | | | | %s |" % " | ".join(j(e[:, r], d + 1 if r < 2 else 2) for r in range(4)))
yr = lambda x: "年 %.2f・落ち込み %.2f" % (x.sum() / YR / 1e4, low(x).max() / 1e4)
print("賭け: ザオプション %d 本・Deriv %d 本(並びの指紋 %s)、%d 日 = %.4f 年。1 年の経路 %d 本(種 %d〜%d × %d)" % ((L == 1).sum(), (L == 2).sum(), hashlib.sha256(repr(BETS).encode()).hexdigest()[:12], N, YR, NSEED * PATHS, SEED, SEED + NSEED - 1, PATHS))
print("確かめ(万円、過去の経路): " + " | ".join("ザオプション b = %g 決まりなし %s、あり %s" % (b, yr(X[0] + b * X[1]), yr(halved(X[0] + b * X[1], b))) for b in (1, 1.664)) + " | Deriv 28 ドル 止めない %s、止める %s" % (yr(28 * YEN * X[2]), yr(28 * YEN * E)))
table("金額(万円。画面だけ)", PAST / 1e4, man, 1)
table("比(利益 = 同じ世界の「1.00 + 0」を 1、落ち込みと止める線 = 予算を 1、割合は %)", np.vstack([PAST[:1] / PAST[0, BASE], PAST[1:] / BUDGET]), ratio, 2)
print("優位なしの利益の比は、割る相手が 0 に近いマイナスなので読まない(1 より大きい = 損が大きい)。")
