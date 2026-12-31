"""台帳 Q257(短期の商品は、考えたとおりの作りか)の (a)(b)(c)(e) と倍率を数える。実物を 1 本も買わないうちに書いた(2026-12-31)。
計算は 1 回だけ: 暗号資産は 2027-01-31 の後、為替は 2027-02-26 の後(それより前と 2 回目は、動かしても止まる。結果は once/ に残る)。

使い方: python3 -B q257_judge.py <記録の standby フォルダー> fx|coin [--go] [--windows FILE] [--ticks DIR] [--final] [--try]
  --go が無い時は、本数と「数える材料がそろっているか」だけを出す(値・勝ち負けは出さない)。--go は、材料がそろっていなければ数えずに止まる(1 回だけの分は使わない)。
  材料 = 最後の日の記録、買えた取引の履歴、項目ごとの本数、倍率、買った日ごとの値の記録、(為替は)取引のある銘柄と日ごとの Deriv のティック。
  --final は、材料がもうこれ以上そろわないと確かめた時だけ --go と一緒に付ける(ある分で数える。本数に届かない項目は「確かめられず」、届いていれば合格にもなる)。値の記録の一部だけが無い取引は、(b) で数えないだけで止まらない(日と本数を出す)。
  --windows FILE は、買えた取引の前後の時間帯の一覧を書く(deriv/tick_fetch2.py で Deriv の公開のティックを取るため)。--ticks DIR は、そのティックで (e) を数える。--try は、作り物の記録での試し(「作り物.txt」を置いたフォルダーだけ)
  為替の順番: --windows → tick_fetch2.py → --ticks を付けて材料を見る → --go --ticks → q257_recount.py(出てきた「(d)」の行を、残った結果から自分で読む)

買えた取引 = 「買えた」と返事が来た注文と、返事が来なかった注文(答えが無い・読めない・http の 3xx と 5xx)のうち、履歴に同じ銘柄・同じ長さの下の取引が、送ってから 30 秒以内(−2〜+30 秒で一番早いもの)の約定で見つかるもの(返事が遅い取引ほど約定も遅いので、外すと (c) が良く見えてしまう)。
履歴 = short_results_demo.csv。そこに無い取引は、to_live.py が毎朝取り込む live_trades_demo.csv から拾う。途中で切れた行は飛ばし、数を出す。
PC の時計のずれ = その日のその窓の注文の行にある clock_off_s の一番小さい値(値が届くのが遅いほど大きく出るので、小さいほど正しい。通信の 0.1 秒は引いてある)。
(a)(b)(c)(e) のどれも、数えられた取引が為替 24 本・暗号資産 30 本に届かなければ、その項目は「確かめられず」。× が 1 つでもあれば不合格、× が無くて「確かめられず」があれば全体も「確かめられず」(合格にしない)。

(a) 判定の時刻 − 約定の時刻 が、商品の長さと 1 秒以内で合う割合(線: 95% 以上)。履歴にある取引で数える
(b) 1 本あたりの不利の平均 D = (約定の時刻に出ていた値 − 建値)+(判定の値 − 判定の時刻に出ていた値)。下を買うので、プラスが不利(線: 為替 0.2 pip、暗号資産は値の 1 万分の 0.3 以下)
    出ていた値 = 同じ銘柄の素の上下(HIGHLOW)の値のうち、値に付いている時刻がその時刻以前で一番新しいもの。5 秒より古ければ数えない
(c) 送ってから約定までの秒(PC の時計のずれを直した後)の真ん中 2 秒以下、9 割の点(小さい順で 0.9 × 本数 を切り上げた番目)4 秒以下
(d) は為替だけ: ここで出る長さごとの D((b) で数えた取引)と倍率の真ん中 m(3 銘柄・記録した平日の一覧の全部)を、q257_recount.py が読んで数える。(b) で数えた取引が 12 本に届かない長さは「確かめられず」
(e) は為替だけ: 同じ取引を Deriv の公開のティックで、同じ秒に買って同じ秒に判定した勝ち負けが 85% 以上一致。20 秒より古いティックは使わない。同値は負けと数える
"""
import bisect, collections, datetime as dt, glob, json, math, os, statistics as st, sys
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import short_files as F
from short_files import UTC, num, when
SECS = {"1M": 60, "3M": 180, "5M": 300}; NAME = {"1M": ("1M", "60S"), "3M": ("3M", "180S"), "5M": ("5M", "300S")}   # 履歴での長さの書き方
YEN = ("USDJPY", "EURJPY", "GBPJPY"); WIN = {"fx": "fix", "coin": "crypto"}; NEED = {"fx": 24, "coin": 30}; LIM = {"fx": 0.2, "coin": 0.3}; FIRST = {"fx": dt.date(2027, 2, 27), "coin": dt.date(2027, 2, 1)}; LAST = {"fx": "20270226", "coin": "20270131"}; EACH = 12   # EACH = (d) に使う長さごとの一番少ない本数
def quotes(root, day, win):
    """{銘柄: ([値に付いている時刻], [値])}。買う前後と判定の前後に届いた値の全部から"""
    q = collections.defaultdict(dict)
    for r in F.both(root, f"short_fast_demo_{day.replace('-', '')}_{win}"):
        p, t, v = r["contract"].split("|"), when(r["rate_at"]), num(r["rate"])
        if len(p) > 3 and p[3] == "HIGHLOW" and t and v: q[p[0]][t] = v
    return {a: (sorted(z), [z[t] for t in sorted(z)]) for a, z in q.items()}
def shown(q, asset, t):
    ts, vs = q.get(asset, ((), ())); i = bisect.bisect_right(ts, t) - 1; return vs[i] if i >= 0 and (t - ts[i]).total_seconds() <= 5 else None
def point90(x): x = sorted(x); return x[math.ceil(0.9 * len(x)) - 1]
def load(root, kind, info=None):
    """買えた取引の一覧。info には、見つからなかったものの数を入れる"""
    info = {} if info is None else info; H = {r["trade_action_id"]: r for n in ("live_trades_demo", "short_results_demo") for r in F.both(root, n)}   # 両方にあれば、後のほう
    R = [r for r in F.both(root, "short_trades_demo") if r["window"] == WIN[kind] and when(r["day"])]; used = {r["trade_id"] for r in R if r["ok"] == "1"}; seen = set(); out = []; Q = {}; clock = {}
    for r in R:
        v = num(r["clock_off_s"])
        if v is not None: clock[r["day"]] = min(v, clock.get(r["day"], v))
    def lost(r, t):   # 返事が来なかった注文の取引を、履歴から探す
        z = [(when(h["start_time"]), k) for k, h in H.items() if k not in used and h["contract"] in [f"{r['pair']}|FD|{d}|HIGHLOW|LOW" for d in NAME[r["dur"]]]]; z = sorted(x for x in z if x[0] and -2 <= (x[0] - t).total_seconds() <= 30)
        return z[0][1] if z else None
    info["返事が無く、履歴にも見つからない注文"] = 0
    for r in R:
        day = r["day"]; sent = when(f"{day}T{r['send_jst']}+09:00") if r["send_jst"] else None; sent = sent - dt.timedelta(seconds=clock[day]) if sent and day in clock else None; k = r["trade_id"]; quiet = r["ok"] != "1"
        if quiet:
            k = lost(r, sent) if sent and "返事なし" in r["note"] else None; used.add(k)
            if not k and "返事なし" in r["note"]: info["返事が無く、履歴にも見つからない注文"] += 1
        if not k or k in seen: continue
        seen.add(k); h = H.get(k) or {}
        if day not in Q: Q[day] = quotes(root, day, r["window"])
        x = dict(day=day, asset=r["pair"], dur=r["dur"], done=bool(h), quiet=quiet, sent=sent, t0=when(h.get("start_time")) or when(r["trading_time"]), t1=when(h.get("expiration_time")), strike=num(h.get("strike")) or num(r["strike"]), final=num(h.get("expiration_strike")), pay=num(h.get("payout_multiplier")), income=num(h.get("income")), seen=num(r["seen_rate"]))
        x["r0"] = shown(Q[day], r["pair"], x["t0"]) if x["t0"] else None; x["r1"] = shown(Q[day], r["pair"], x["t1"]) if x["t1"] else None; out.append(x)
    A = {r["pair"] for r in R}; info["どの注文とも結びつかない短期の下の取引(履歴)"] = sum(1 for k, h in H.items() if k not in seen and "|FD|" in h["contract"] and h["contract"].endswith("|LOW") and h["contract"].split("|")[0] in A); info["時計の差が 1 つも無い日"] = len({r["day"] for r in R} - set(clock)); return out
def whatif(root):
    """並べるだけ: ゴトー日の 9:55:00 ちょうど・+3 秒に、業者がその時に出していた値で下を買い、1 分・3 分後の値で判定していたら。{(遅れ, 長さ): [勝ち, 同値, 本数]}"""
    o = collections.defaultdict(lambda: [0, 0, 0])
    for y in sorted({os.path.basename(f).split("_")[3] for f in glob.glob(os.path.join(root, "short_fast_demo_*_fix*.csv"))}):
        day = f"{y[:4]}-{y[4:6]}-{y[6:]}"; q = quotes(root, day, "fix"); t = when(day + "T00:55:00Z")
        for late in (0, 3):
            for d in ("1M", "3M"):
                for a in YEN:
                    u = t + dt.timedelta(seconds=late); e, x = shown(q, a, u), shown(q, a, u + dt.timedelta(seconds=SECS[d]))
                    if None not in (e, x): z = o[(late, d)]; z[0] += x < e; z[1] += x == e; z[2] += 1
    return o
def unit(x): return 0.01 if x["asset"].endswith("JPY") else x["strike"] * 1e-4 if x["asset"][:3] in ("XBT", "ETH", "BTC") else 0.0001
def bad(x): return (x["r0"] - x["strike"]) / unit(x), (x["final"] - x["r1"]) / unit(x)   # 下を買うので、建値が低い・判定の値が高い = 不利(プラス)
def deriv(folder):
    """{銘柄: ([秒], [値])}。deriv/tick_fetch2.py の保存の形。読めない行は飛ばして、数を出す"""
    K = collections.defaultdict(dict); n = 0
    for f in glob.glob(os.path.join(folder, "frx*.jsonl")):
        for l in open(f, encoding="utf-8", errors="replace"):
            try: o = json.loads(l); K[os.path.basename(f)[3:-6]].update(zip(o["times"], map(float, o["prices"])))
            except (ValueError, KeyError, TypeError): n += 1
    if n: print("  読めないティックの行", n)
    return {p: (sorted(z), [z[t] for t in sorted(z)]) for p, z in K.items()}
def tick(K, p, t):   # その時刻以前の最後のティック。20 秒より古ければ数えない(q239_ticks.py と同じ)
    ts, vs = K.get(p, ((), ())); i = bisect.bisect_right(ts, t.timestamp()) - 1; return vs[i] if i >= 0 and t.timestamp() - ts[i] <= 20 else None
def same(x, K):
    a, b = tick(K, x["asset"], x["t0"]), tick(K, x["asset"], x["t1"]); return None if a is None or b is None else (b < a) == (x["final"] < x["strike"])
def main(root, kind, go=False, windows=None, ticks=None, start=lambda: None, final=False):
    info = {}; T = load(root, kind, info); A = [x for x in T if x["t0"] and x["t1"]]; B = [x for x in A if None not in (x["r0"], x["r1"], x["strike"], x["final"])]; C = [x for x in T if x["t0"] and x["sent"]]
    print(f"{kind}: 買えた {len(T)} 本(要る数 {NEED[kind]})・日数 {len({x['day'] for x in T})}・履歴あり {sum(x['done'] for x in T)}・返事が来なかったが履歴にあった {sum(x['quiet'] for x in T)} / 数えられる本数 (a) {len(A)} (b) {len(B)} (c) {len(C)}")
    P = collections.defaultdict(list); Y = collections.defaultdict(list)
    for f in sorted({os.path.basename(f)[:-4].removesuffix("_b") for f in glob.glob(os.path.join(root, f"short_payouts_demo_*_{WIN[kind]}*.csv"))}):
        for r in F.both(root, f):
            t = when(r["day"])
            if t and r["type"] == "HIGHLOW" and num(r["payout_low"]) and t.weekday() < (5 if kind == "fx" else 7): P[(r["dur"], r["asset"])].append(num(r["payout_low"])); Y[(r["dur"], r["asset"])].append((r["day"][5:], num(r["payout_low"])))
    m = {d: st.median(y) for d in {k[0] for k in P} for y in [[v for (e, a), z in P.items() if e == d and (kind == "coin" or a in YEN) for v in z]] if y}
    want = ("1M", "3M") if kind == "fx" else ("5M",); [print("  ★", k, n) for k, n in info.items() if n]; [print(f"  ★ 倍率の記録が無い長さ {d}") for d in want if d not in m]; F.skipped() and print("  ★ 使えない行:", F.skipped())
    K = deriv(ticks) if ticks else {}; e = [v for v in (same(x, K) for x in A if None not in (x["strike"], x["final"])) if v is not None]; need = NEED[kind]; few = len(T) < need; old = sum(not x["done"] for x in T)
    if kind == "fx": print(f"  Deriv のティックで数えられる本数 (e) {len(e)}" + ("" if ticks else "(--ticks が無い)"))
    lack = ([] if glob.glob(os.path.join(root, f"short_payouts_demo_{LAST[kind]}_{WIN[kind]}*.csv")) else [f"最後の日({LAST[kind]})の記録が無い(フォルダーが違うか、古い)"]) + ([f"買えたのに履歴に無い取引 {old} 本"] if old else [])
    lack += [f"{k} が {n} 本(要る数 {need})" for k, n in [("買えた取引", len(T)), ("(a)", len(A)), ("(b)", len(B)), ("(c)", len(C))] + ([("(e)", len(e))] if kind == "fx" else []) if n < need] + [f"倍率の記録が無い長さ {d}" for d in want if d not in m]
    gone = [d for d in sorted({x["day"] for x in A}) if all(x["r0"] is None and x["r1"] is None for x in A if x["day"] == d)]; dry = sorted({(x["asset"], x["day"]) for x in A if None not in (x["strike"], x["final"]) and same(x, K) is None}) if ticks else []   # 途中の日や、1 つの銘柄だけが抜けていると、残りだけで答えが変わる
    lack += ([f"買った日の値の記録(short_fast)が無い {'・'.join(gone)}"] if gone else []) + ([f"Deriv のティックが無い所 {'・'.join(' '.join(z) for z in dry)}"] if dry else [])
    part = collections.Counter(x["day"] for x in A if None in (x["r0"], x["r1"]) and x["day"] not in gone); part and print("  値の記録が一部無くて (b) で数えない取引: " + "・".join(f"{d} {n} 本" for d, n in sorted(part.items())))
    if lack: print("  ★ 材料がそろっていない: " + " / ".join(lack))
    if windows: open(windows, "w").write("".join(f"frx{x['asset']} {int(x['t0'].timestamp()) - 40} {int(x['t1'].timestamp()) + 5}\n" for x in A))
    if not go: return print(("" if lack else "そろっている。") + "値は出していない(--go を付けると数える。計算は 1 回だけ)")
    if lack and not final: sys.exit("数えない(1 回だけの分は使っていない)。材料をそろえてから。もうこれ以上そろわないと確かめた時だけ --final を付ける")
    start(); mark = {}
    def ox(k, c, n):
        if few: return ""
        mark[k] = "確かめられず" if n < need else "○" if c else "×"; return " → " + ("本数が足りない(確かめられず)" if n < need else mark[k])
    if few: print("本数が足りない → 確かめられず(下の数は並べるだけ。合否は付けない)")
    if not (A and B and C): return print("数える材料がそろっていない → 確かめられず")
    fit = sum(abs((x["t1"] - x["t0"]).total_seconds() - SECS[x["dur"]]) <= 1 for x in A) / len(A); D = round(st.mean(sum(bad(x)) for x in B), 6); sec = [(x["t0"] - x["sent"]).total_seconds() for x in C]; mid, p90 = st.median(sec), point90(sec)
    print(f"(a) 時刻が合う {100 * fit:.1f}%{ox("a", fit >= .95, len(A))}\n(b) 不利の平均 D {D:+.3f}(線 {LIM[kind]}){ox("b", D <= LIM[kind], len(B))}\n(c) 約定まで 真ん中 {mid:.2f} 秒・9 割の点 {p90:.2f} 秒{ox("c", mid <= 2 and p90 <= 4, len(C))}")
    if kind == "fx": print(f"(e) Deriv のティックと勝ち負けが同じ {sum(e)}/{len(e)}" + (f" = {100 * sum(e) / len(e):.1f}%{ox('e', sum(e) >= .85 * len(e), len(e))}" if e else " → 数えられない(確かめられず)"))
    print(f"{'(a)(b)(c)(e) のまとめ' if kind == 'fx' else 'まとめ'}: " + ("不合格" if "×" in mark.values() else "合格" if all(mark.get(k) == "○" for k in ("abce" if kind == "fx" else "abc")) else "確かめられず(合格にしない)") + ("。(d) は q257_recount.py で" if kind == "fx" and not few and "×" not in mark.values() else ""))
    for d in sorted({x["dur"] for x in B}):
        z = [bad(x) for x in B if x["dur"] == d]; print(f"  {d}: {len(z)} 本・建値の不利 {st.mean(a for a, _ in z):+.3f}・判定の不利 {st.mean(b for _, b in z):+.3f}・合わせて {st.mean(a + b for a, b in z):+.3f}")
    if kind == "fx": nb = collections.Counter(x["dur"] for x in B); print("(d) q257_recount.py が読む値:", " ".join(f"{d[0]}:{st.mean(sum(bad(x)) for x in B if x['dur'] == d):.4f}:{m[d]}" if not few and d in m and nb[d] >= EACH else f"[{d} は{'買えた本数が足りない' if few else '倍率 m が無い' if d not in m else f'(b) で数えた取引が {nb[d]} 本({EACH} 本から)'} → 確かめられず]" for d in want))
    print("並べるだけ:"); W = [x for x in T if None not in (x["strike"], x["final"])]; win = lambda z: f"勝ち {sum(x['final'] < x['strike'] for x in z)} 同値 {sum(x['final'] == x['strike'] for x in z)} / {len(z)} 本"; print("   履歴のある取引の全部:", win(W), f"= {100 * sum(x['final'] < x['strike'] for x in W) / len(W):.1f}%" if W else "")
    for k in sorted({(x["asset"], x["dur"]) for x in W}):
        z = [x for x in B if (x["asset"], x["dur"]) == k]; mean = lambda v: f"{st.mean(v):+.3f}" if v else "-"; print("  ", *k, win([x for x in W if (x["asset"], x["dur"]) == k]), f"・D {mean([sum(bad(x)) for x in z])}({len(z)} 本)・送った時の値 − 建値 {mean([(x['seen'] - x['strike']) / unit(x) for x in z if x['seen']])}")
    if kind == "fx": print("  買う時刻だけを変えた時(届いた値で):", " / ".join(f"9:55:{late:02d} {d} {w} 勝ち {e} 同値 {n} 本" for (late, d), (w, e, n) in sorted(whatif(root).items())))
    for k in sorted(P): print("  倍率(下)", *k, "真ん中", st.median(P[k]), "幅", min(P[k]), "〜", max(P[k]), f"({len(P[k])} 回)", "変わった日:", " → ".join(f"{d} {v}" for i, (d, v) in enumerate(Y[k]) if i == 0 or v != Y[k][i - 1][1]))
if __name__ == "__main__":
    a = sys.argv[3:]; val = lambda k: a[a.index(k) + 1] if k in a else None; root, kind = sys.argv[1:3]; go = "--go" in a; ticks = val("--ticks")
    files = lambda: sorted(glob.glob(os.path.join(root, f"short_*_{WIN[kind]}*.csv")) + [f for n in ("short_trades_demo", "short_results_demo", "live_trades_demo") for f in glob.glob(os.path.join(root, n + "*.csv"))] + (glob.glob(os.path.join(ticks, "*.jsonl")) if ticks else []))
    if go:
        with F.once(f"q257_{kind}", FIRST[kind], files, "--try" in a, made=[root]) as start: main(root, kind, True, val("--windows"), ticks, start, "--final" in a)
    else: main(root, kind, False, val("--windows"), ticks)
