"""短期の商品の実測を数える道具(short_files.py・q257_judge.py・q257_recount.py・short_day.py と、q253_judge.py・q256_judge.py・deriv/tick_fetch2.py の一部)の試験。答えの分かっている作り物の記録を一時フォルダーに作り、そのとおりに読むかを見る。外にはつながない。
使い方: python3 -B test_short_tools.py   (数えるのは 1 回だけなので、道具を直した時は、本物の記録に --go を付ける前に必ずこれを通す)
"""
import contextlib, datetime as dt, glob, io, json, os, random, sys, tempfile
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import short_day as Y, short_files as F, q257_judge as J, q257_recount as N
D = dt.date; TMP = tempfile.TemporaryDirectory(); NG = []; SEC = {"1M": 60, "3M": 180, "5M": 300}
FX = [D(2027, 1, 8), D(2027, 1, 15), D(2027, 1, 29), D(2027, 2, 5), D(2027, 2, 19), D(2027, 2, 25), D(2027, 2, 26)]; CO = [D(2027, 1, 6) + dt.timedelta(days=i) for i in range(26)]
def check(what, ok): print("OK" if ok else "NG", what); ok or NG.append(what)
def iso(t): return t.astimezone(F.UTC).strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (t.microsecond // 1000)
def table(path, rows, name=None):
    h = F.HEAD[name or next(k for k in F.HEAD if os.path.basename(path).startswith(k))]
    with open(path, "w", encoding="utf-8") as f: f.write(",".join(h) + "\n" + "".join(",".join(str(r.get(c, "")) for c in h) + "\n" for r in rows))
def said(f, *a, **k):
    b = io.StringIO(); F.BAD.clear()
    with contextlib.redirect_stdout(b):
        try: f(*a, **k)
        except SystemExit as e: print("止まった:", e)
    return b.getvalue()
def make(kind, days, strike_bad=0., judge_bad=0., lag=.7, longer=0., gap=False, off=1.5, flip=1):
    """0.5 秒ごとの値と注文。strike_bad・judge_bad = 買い手に不利なずれ(為替は pip、暗号資産は 1 万分の 1)、off = PC の時計の進み(秒)"""
    R = tempfile.mkdtemp(dir=TMP.name); rnd = random.Random(3); T = []; H = []; K = {}; fx = kind == "fx"; win = "fix" if fx else "crypto"; os.mkdir(R + "/ticks")
    pairs = [("USDJPY", 150., 3), ("EURJPY", 170., 3), ("GBPJPY", 200., 3)] if fx else [("XBTUSD", 1e5, 2), ("ETHUSD", 3e3, 2)]; durs = ("1M", "3M") if fx else ("5M",)
    for d in days:
        at = lambda h, m, s: dt.datetime(d.year, d.month, d.day, h, m, s, tzinfo=F.JST); base = at(9, 54, 50) if fx else at(20, 4, 50); fast = []; P = {}
        for a, v, dg in pairs:
            P[a] = []; step = .002 if fx else v * 2e-5
            for k in range(760):
                t = base + dt.timedelta(seconds=k * .5); v = round(v + rnd.choice((-1, 0, 1)) * step, dg); P[a].append((t, v)); K.setdefault(a, {})[int(t.timestamp())] = v
                if not (gap and 21 <= k * .5 <= 40): fast += [dict(recv_utc=iso(t + dt.timedelta(seconds=.3 + off)), contract=f"{a}|FD|{durs[0]}|HIGHLOW|LOW", rate=v, rate_at=iso(t)), dict(recv_utc=iso(t + dt.timedelta(seconds=.3 + off)), contract=f"{a}|FD|1M|SPREAD|LOW", rate=v + 9, rate_at=iso(t))]
        seen = lambda a, t: [v for x, v in P[a] if x <= t][-1]
        for i, (a, du) in enumerate((a, du) for du in durs for a, *_ in pairs):
            send = (at(9, 55, 11) if fx else at(20, 5, 0)) + dt.timedelta(seconds=1.2 * i); fill = send + dt.timedelta(seconds=lag); end = fill + dt.timedelta(seconds=SEC[du] + longer); r0, r1 = seen(a, fill), seen(a, end); u = .01 if fx else r0 * 1e-4; s, f = r0 - strike_bad * u, r1 + judge_bad * u; n = str(len(T) + 1)
            T.append({"day": d, "window": win, "pair": a, "dur": du, "try": 0, "send_jst": (send + dt.timedelta(seconds=off)).strftime("%H:%M:%S.%f")[:-3], "clock_off_s": off, "resp_ms": 700, "http": 200, "ok": 1, "trade_id": n, "seen_rate": r0, "seen_at": iso(fill), "payout_seen": 1.9, "strike": s, "trading_time": iso(fill), "close_time": iso(end)})
            H.append(dict(trade_action_id=n, contract=f"{a}|FD|{du.replace('1M', '60S')}|HIGHLOW|LOW", amount=1000, payout_multiplier=1.9, strike=s, expiration_strike=f, income=1900 if f < s else 0, status="Closed", start_time=iso(fill), expiration_time=iso(end)))
        fast.sort(key=lambda r: r["recv_utc"]); y = f"{d:%Y%m%d}"; table(f"{R}/short_fast_demo_{y}_{win}.csv", fast); table(f"{R}/short_payouts_demo_{y}_{win}.csv", [dict(day=d, window=win, t_jst="09:45:00", asset=a, dur=du, type="HIGHLOW", payout_high=1.9, payout_low=1.9) for a, *_ in pairs for du in durs])
    for a, z in K.items():
        ts = sorted(z); open(f"{R}/ticks/frx{a}.jsonl", "w").write(json.dumps(dict(s="frx" + a, a=ts[0], b=ts[-1], times=ts, prices=[z[t] * flip for t in ts])) + "\n")
    c = len(T) // 2; table(R + "/short_trades_demo.csv", T[:c + 1]); table(R + "/short_trades_demo_b.csv", T[c:]); table(R + "/short_results_demo.csv", H); return R   # 途中から「_b」に書かれ、1 行重なった場合
def rewrite(path, f): s = open(path, encoding="utf-8").read(); open(path, "w", encoding="utf-8").write(f(s))
def judge():
    go = lambda R, kind, final=True, **k: said(J.main, R, kind, True, final=final, **k); line = lambda o, h: next((x for x in o.splitlines() if x.startswith(h)), "")
    R = make("fx", FX, .1, .05); o = go(R, "fx", ticks=R + "/ticks"); check("Q257 為替: 42 本・D 0.15・0.70 秒・4 つとも ○", "買えた 42 本" in o and "D +0.150" in o and "真ん中 0.70 秒" in o and all("○" in line(o, h) for h in ("(a)", "(b)", "(c)", "(e)")) and "1:0.1500:1.9 3:0.1500:1.9" in o)
    check("まとめと (d) の行", "のまとめ: 合格" in o and line(o, "(d)").endswith("読む値: 1:0.1500:1.9 3:0.1500:1.9")); seen = []; stop = lambda what, R, **k: (seen.clear(), check(f"足りないと数えない: {what}", "数えない(1 回だけの分は使っていない)" in (z := go(R, "fx", final=False, start=lambda: seen.append(1), **k)) and not seen and not any(x in z for x in ("○", "×", "勝ち", "D +", "不利の"))))
    check("材料がそろっていれば、--final なしで数える", "のまとめ: 合格" in go(R, "fx", final=False, ticks=R + "/ticks", start=lambda: seen.append(1)) and seen == [1]); stop("--ticks を忘れた", R); stop("フォルダーが違う", TMP.name, ticks=R + "/ticks"); Q = make("fx", FX[:5]); stop("記録が古い(最後の日が無い)", Q, ticks=Q + "/ticks"); Q = make("fx", FX); rewrite(Q + "/short_results_demo.csv", lambda s: "\n".join(s.splitlines()[:-1]) + "\n"); stop("買えた取引の 1 本が履歴に無い", Q, ticks=Q + "/ticks"); [os.remove(f) for f in glob.glob(Q + "/short_payouts_*")]; stop("倍率が無い", Q, ticks=Q + "/ticks")
    Q = make("fx", FX); os.remove(Q + "/short_fast_demo_20270129_fix.csv"); stop("途中の 1 日の、値の記録が無い", Q, ticks=Q + "/ticks"); check("無い日を名指しする", "short_fast)が無い 2027-01-29" in said(J.main, Q, "fx", False, ticks=Q + "/ticks")); Q = make("fx", FX); os.remove(Q + "/ticks/frxGBPJPY.jsonl"); stop("1 つの銘柄のティックが無い", Q, ticks=Q + "/ticks"); check("無い銘柄を名指しする", "ティックが無い所 GBPJPY 2027-01-08" in said(J.main, Q, "fx", False, ticks=Q + "/ticks"))
    Q = make("fx", FX); T = [r for r in {r["trade_id"]: r for r in F.both(Q, "short_trades_demo")}.values() if r["dur"] == "1M" or int(r["trade_id"]) <= 18]; os.remove(Q + "/short_trades_demo_b.csv"); table(Q + "/short_trades_demo.csv", T); o = go(Q, "fx", ticks=Q + "/ticks"); check("3 分が 9 本だけ → (d) は 1 分だけ", "買えた 30 本" in o and line(o, "(d)").endswith("読む値: 1:0.0000:1.9 [3M は(b) で数えた取引が 9 本(12 本から) → 確かめられず]"))
    o = said(J.main, R, "fx", False); check("--go が無ければ、ずれ・勝ち・合否を出さない", not any(x in o for x in ("○", "×", "勝ち", "D +", "不利"))); check("材料がそろった時だけ「そろっている」と出す", "そろっている。" not in o and "そろっている。" in said(J.main, R, "fx", False, ticks=R + "/ticks"))
    Q = make("fx", FX); rewrite(Q + "/short_fast_demo_20270129_fix.csv", lambda s: "".join(l + "\n" for l in s.splitlines() if l < "2027-01-29T00:57")); o = said(J.main, Q, "fx", False, ticks=Q + "/ticks"); check("値の記録が途中で切れた日は、数えない取引の日と本数を出す(止まらない)", "(b) で数えない取引: 2027-01-29 3 本" in o and "(b) 39" in o and "そろっている。" in o)
    check("不利 0.40 → (b) だけ ×", "×" in line(o := go(make("fx", FX, .3, .1), "fx"), "(b)") and "○" in line(o, "(a)") and "○" in line(o, "(c)")); check("有利なずれ → (b) ○", "○" in line(go(make("fx", FX, -.1), "fx"), "(b)"))
    check("約定まで 2.5 秒 → (c) ×", "×" in line(go(make("fx", FX, lag=2.5), "fx"), "(c)")); check("長さが 1.5 秒ちがう → (a) × → まとめは不合格", "×" in line(o := go(make("fx", FX, longer=1.5), "fx"), "(a)") and "まとめ: 不合格" in o)
    o = go(make("fx", FX[:2]), "fx"); check("2 日だけ → 確かめられず。(d) の値も出さない", "まとめ: 確かめられず" in o and not any(x in o for x in ("○", "×")) and "読む値: [" in o); R = make("fx", FX, flip=-1); check("公開の値が逆に動く → (e) ×", "×" in line(go(R, "fx", ticks=R + "/ticks"), "(e)"))
    check("暗号資産: 52 本・D 0.2", "買えた 52 本" in (o := go(make("coin", CO, .2), "coin", final=False)) and "D +0.200" in o and "まとめ: 合格" in o)
    R = make("fx", FX, .1, .05); T = F.both(R, "short_trades_demo"); T = list({r["trade_id"]: r for r in T}.values()); [r.update(ok=0, trade_id="", strike="", trading_time="", close_time="", http="", note="返事なし(買えたか不明)") for r in T[:5]]; os.remove(R + "/short_trades_demo_b.csv"); table(R + "/short_trades_demo.csv", T); o = go(R, "fx"); check("返事が来なかった 5 本も、履歴から拾って数える", "買えた 42 本" in o and "履歴にあった 5" in o and "D +0.150" in o)
def reader():
    p = TMP.name + "/short_payouts_demo_20270108_fix.csv"; h = ",".join(F.HEAD["short_payouts_demo"]); r = lambda a: f"2027-01-08,fix,09:45:00,{a},1M,HIGHLOW,1.9,1.9,Open,a,b"
    def got(t): F.BAD.clear(); open(p, "w", encoding="utf-8").write(t); return [x["asset"] for x in F.read(p)], F.BAD[os.path.basename(p)]
    good = "\n".join((h, r("A"), r("B"), r("C"))) + "\n"; check("ふつうの表", got(good) == (["A", "B", "C"], (0, False))); check("書きかけの行は飛ばして数える", got(good + r("D")[:30])[0] == ["A", "B", "C"] and F.BAD[os.path.basename(p)][0] == 1)
    check("見出しが消えていても読む", got("\n".join((r("A"), r("B"))) + "\n") == (["A", "B"], (0, True))); check("見出しの文字がこわれていても読む", got(good.replace("payout_low", "payoot_low")) == (["A", "B", "C"], (1, True))); p2 = TMP.name + "/live_trades_demo.csv"; open(p2, "w", encoding="utf-8").write("7,USDJPY|FD|60S|HIGHLOW|LOW,USDJPY,LOW,1000,1.9,1,1,0,Closed,,2027-01-08T00:55:10.1Z,2027-01-08T00:56:10.1Z\n8,X,Y,LOW,1000,1.9,1,1,0,Closed,,2027-01-08T00:55:10.1Z,2027-01-08T00:56\n"); F.BAD.clear(); check("履歴の見出しが消えていても読み、判定の時刻が切れた行は使わない", [r["trade_action_id"] for r in F.read(p2)] == ["7"] and F.BAD["live_trades_demo.csv"] == (1, True)); check("NUL の塊は行の切れ目", got("\n".join((h, r("A"), r("B")[:20])) + "\0" * 512 + r("C") + "\n")[0] == ["A", "C"]); check("ファイルが無ければ空", F.read(p + "x") == [])
def guard():
    box = TMP.name + "/once"; f = TMP.name + "/data.csv"; open(f, "w").write("x\n"); past, later = D(2026, 12, 1), D(2999, 1, 1); ls = lambda: sorted(os.listdir(box)) if os.path.isdir(box) else []
    def run(first, body, trial=False, made=()):
        b = io.StringIO(); e = None
        with contextlib.redirect_stdout(b):
            try:
                with F.once("t", first, lambda: [f], trial, box, made) as start: body(start)
            except BaseException as x: e = x
        return b.getvalue(), e
    def crash(s): s(); print("半分"); raise ValueError("止まった")
    def halt(): raise KeyboardInterrupt
    o, e = run(later, lambda s: (s(), print("値"))); check("決めた日より前は動かない", isinstance(e, SystemExit) and "値" not in o and ls() == []); mid = []; run(past, lambda s: (s(), mid.append((ls(), open(box + "/t_止まった1.txt", encoding="utf-8").read())), halt())); check("値を出す前に、数え始めた印と指紋が残る(途中で止められても分かる)", mid[0][0] == ["t_止まった1.txt"] and "数え始めた" in mid[0][1] and "data.csv " in mid[0][1] and ls() == mid[0][0]); os.remove(box + "/t_止まった1.txt"); run(past, crash); check("途中で止まった回は別の名前で残り、数え直せる", ls() == ["t_止まった1.txt"])
    o, e = run(past, lambda s: (s(), print("値 1"))); check("1 回目は、使ったファイルの指紋と一緒に残る", e is None and "値 1" in open(box + "/t.txt", encoding="utf-8").read() and "data.csv " in open(box + "/t.txt", encoding="utf-8").read()); o, e = run(past, lambda s: (s(), print("値 2"))); check("2 回目は動かない", isinstance(e, SystemExit) and "値" not in o.replace("もう数えて", "")); before = ls()
    real = TMP.name + "/real"; os.mkdir(real); o, e = run(past, lambda s: (s(), print("値 3")), True, [real]); check("--try は、本物の記録(印の無い置き場)では動かない", isinstance(e, SystemExit) and "値" not in o); open(real + "/" + F.MADE, "w").close(); o, e = run(later, lambda s: (s(), print("値 4")), True, [real]); check("作り物なら動き、何も残さない", e is None and "値 4" in o and ls() == before)
def recount():
    r = N.rounds(); check("(d): 置いてある 2,591 回が、Q239 の表と同じ", (len(r), N.won(r, 1, 0), N.won(r, 3, 0)) == N.SAME == (2591, 1588, 1639) and {x[1] for x in r} == set(J.YEN) and sum(x[0] >= N.Y3 for x in r) == 507)
    box = TMP.name + "/once2"; os.mkdir(box); D8 = D(2025, 1, 6); R = [(D(2020, 1, 6) if i < 2000 else D8, "USDJPY", {1: 2 if i % 100 < 61 else 0, 3: 8}) for i in range(2591)]; keep = N.rounds, N.SAME, N.FIRST; N.rounds = lambda: R; N.SAME = (2591, N.won(R, 1, 0), 2591); N.FIRST = D(2026, 12, 1); ls = lambda: sorted(os.listdir(box)); last = lambda o: next((l for l in o.splitlines() if l.startswith("Q257(為替)の答え")), "")
    def put(x, m="合格。(d) は q257_recount.py で"): open(box + "/q257_fx.txt", "w", encoding="utf-8").write(f"(a) x\n(a)(b)(c)(e) のまとめ: {m}\n(d) q257_recount.py が読む値: {x}\n使ったファイル\n")
    def again(*a): os.path.exists(box + "/q257_recount.txt") and os.remove(box + "/q257_recount.txt"); put(*a); return said(N.main, ["--go"], box)
    check("(d): 先に q257_judge.py を数えていなければ動かない", "まだ数えない" in said(N.main, ["--go"], box) and ls() == []); none = "[1M は無い → 確かめられず] [3M は無い → 確かめられず]"; check("(d): どちらの長さも値が無ければ数えず、答えだけを出す", "値が無い" in (o := again(none)) and last(o).endswith("→ 確かめられず(合格にしない)") and last(again(none, "不合格")).endswith("→ 不合格") and ls() == ["q257_fx.txt"]); o = said(N.main, [], box); check("(d): --go が無ければ、材料の確かめだけ", "Q239 の表と同じ" in o and not any(x in o for x in ("○", "×", "全期間")))
    N.SAME = (2591, 1, 2591); check("(d): 材料が違えば数えない", "数えない" in again("1:0.0500:1.9 3:0.4000:1.9") and ls() == ["q257_fx.txt"]); N.SAME = (2591, N.won(R, 1, 0), 2591); o = again("1:-0.0500:1.9 3:0.4000:1.95"); z = [l for l in o.splitlines() if l.startswith("(d)")]; check("(d): 残った結果から D と m を読む。マイナスの D は 0。全部の回に当てる " + " / ".join(z)[:160], len(z) == 2 and "D 0.0000 pip・m 1.9 → 線 55.63%" in z[0] and z[0].endswith("→ ○") and "線 54.28%" in z[1] and "(0/2591)" in z[1] and z[1].endswith("→ ×") and "q257_recount.txt" in ls()); check("(d): 2 回目は動かない", "もう数えてある" in said(N.main, ["--go"], box))
    check("為替の答え: 片方の長さだけ ○ なら、その長さだけ合格", last(o).endswith("→ 合格(1 分)") and last(again("1:0.0000:1.9 [3M は(b) で数えた取引が 9 本(12 本から) → 確かめられず]")).endswith("→ 合格(1 分)") and last(again("1:0.0000:1.9 3:0.0000:1.9")).endswith("→ 合格(1 分・3 分)")); check("為替の答え: どちらも ○ でなければ不合格", last(again("1:0.4000:1.9 [3M は無い → 確かめられず]")).endswith("→ 不合格"))
    check("為替の答え: ほかの項目が不合格・確かめられずなら、(d) が ○ でも合格にしない", last(again("1:0.0000:1.9 3:0.0000:1.9", "不合格")).endswith("→ 不合格") and last(again("1:0.0000:1.9 3:0.0000:1.9", "確かめられず(合格にしない)")).endswith("→ 確かめられず(合格にしない)")); N.rounds, N.SAME, N.FIRST = keep
def past():
    try: import q253_judge as S3, q256_judge as S6
    except ImportError as e: return print("飛ばした(Q253・Q256 の道具は numpy が要る):", e)
    MV, S = S3.past(); check("Q253: 置いてある過去の側が、登録の時と同じ 862 回・3,828 日", len(S) == 862 and len(MV) == 3828 and max(MV) == D(2026, 12, 30) and sum(m[5] >= 2 for _, m in S) == sum(MV[d][5] >= 2 for d, _ in S))
    jan = lambda v, n=8: {f"2027-01-{i + 2:02d}": [v] for i in range(n)}; feb = lambda v, n=8: {f"2027-02-{i + 6:02d}": [v] for i in range(n)}; check("Q256 (ア): 1 月の回か、今の回のどちらかで 1.85 に届かなければ、やめる", S6.enough({**jan(1.9), **feb(1.9)}) and not S6.enough({**jan(1.8), **feb(1.9, 20)}) and not S6.enough({**jan(1.9), **feb(1.8, 20)}) and S6.enough({**jan(1.8, 3), **feb(1.9)}) and not S6.enough(jan(1.9, 3)))
def spread():
    """Q253: 答えの分かっている値の表と、仲値の線の記録で、止まるべき時に止まるか"""
    try: import numpy as np, q253_judge as S
    except ImportError as e: return print("飛ばした(Q253 の道具は numpy が要る):", e)
    MV, _ = S.past(); days = [D(2027, 1, x) for x in (8, 15, 20, 25, 27, 29)]; live = TMP.name + "/live"; os.mkdir(live); open(live + "/to_live.py", "w").write("import datetime as dt\nDAYS = [dt.date(2027, 1, x) for x in (8, 15, 20, 25, 27, 29)] + [dt.date(2027, 3, 5)]\ndef is_gotobi(d): return d in DAYS\n")
    def made(start=D(2026, 1, 1), shift=0, odd=None):   # 過去の側と同じ動きの、1 分ごとの小さな値の表(過去の側を Deriv の足で埋めた 73 日だけは、別の動き)。その後の平日は 3 分・5 分とも 3 pip 下がる。shift = 時刻のずれ(分)、odd = 3 分後の値を 0.05 pip だけ変える日
        T0 = int(dt.datetime(start.year, start.month, start.day, tzinfo=F.UTC).timestamp()) // 60; n = (D(2027, 2, 27) - start).days; o = np.full(1440 * n, -1, np.int32); rnd = random.Random(5)
        for j in range(n):
            d = start + dt.timedelta(days=j); m = MV.get(d, {3: 60, 5: 60}); i = 1440 * j + 55
            if d.weekday() > 4: continue
            o[i - 20:i + 20] = [300000 + rnd.randrange(-400, 400) for _ in range(40)]; e = 7 if D(2026, 5, 4) <= d <= D(2026, 8, 7) or D(2026, 12, 28) <= d <= max(MV) else 0; o[i], o[i + 3], o[i + 5] = 300000, 300000 - m[3] - e - (d == odd), 300000 - m[5] - e
        p = f"{TMP.name}/tab_{start}_{shift}_{odd}.npz"; np.savez(p, t0=T0 + shift, USDJPY_o=o, USDJPY_c=o); return p
    def feed(days, no3=()):   # 0.5 秒ごとに、5 分は 1.5 pip・3 分は 1.2 pip だけ離れた上下の線
        R = tempfile.mkdtemp(dir=TMP.name); open(R + "/" + F.MADE, "w").close()
        for d in days:
            t = dt.datetime(d.year, d.month, d.day, 9, 54, 50, tzinfo=F.JST); y = f"{d:%Y%m%d}"; table(f"{R}/short_fast_demo_{y}_fix.csv", [dict(recv_utc=iso(t + dt.timedelta(seconds=.5 * i + .1)), contract=f"USDJPY|FD|{q}|SPREAD|{x}", rate=150, rate_at=iso(t + dt.timedelta(seconds=.5 * i)), strike=round(150 + g * w, 4)) for i in range(120) for q, w in (("5M", .015), ("3M", .012)) if q == "5M" or d not in no3 for x, g in (("HIGH", 1), ("LOW", -1))])
            table(f"{R}/short_payouts_demo_{y}_fix.csv", [dict(day=d, window="fix", t_jst="09:45:00", asset="USDJPY", dur=q, type=k, payout_high=v, payout_low=v) for q, w in (("5M", 5.0), ("3M", 3.0)) for k, v in (("SPREAD", w), ("HIGHLOW", 1.9))])
        return R
    keep = S.ARG, S.today; S.today = lambda: D(2027, 2, 1); tab = made(); full = feed(days); see = lambda R, *a, t=tab: (setattr(S, "ARG", ["q253_judge.py", t, live, R, *a]), said(S.main))[1]; z = lambda f: S.later(f, max(MV), MV)[2]; ok = "そろっている。"
    n = 185; off, one, new = made(shift=1), made(odd=D(2026, 12, 10)), made(D(2026, 12, 14)); check(f"Q253: 値の表の時刻のずれに気づく。Deriv で埋めた日は比べない({n} 日)", z(tab) == ([], n) and len(z(off)[0]) > .9 * n and ok in see(full) and "過去の側と重なる日で違う" in (o := see(full, t=off)) and ok not in o)
    check("Q253: 重なる日が 1 日でも違えば、その日を名指しして止まる", z(one) == ([D(2026, 12, 10)], n) and ok not in (o := see(full, t=one)) and ": 2026-12-10 →" in o); check("Q253: 過去の側と比べられない表は、--unchecked を付けた時だけ数える。比べられる表には付けられない", ok not in (o := see(full, t=new)) and "確かめてから --unchecked" in o and ok in see(full, "--unchecked", t=new) and ok not in see(full, "--unchecked") and ok not in see(full, "--unchecked", t=one))
    a, b, c = feed([d for d in days if d != D(2027, 1, 20)]), feed(days[:5]), feed(days, no3=[D(2027, 1, 15)]); check("Q253: 途中のゴトー日が抜けていれば、名指しして止まる。--lost は、ぴったり同じ日だけ", ok not in (o := see(a)) and "--lost 2027-01-20" in o and ok in see(a, "--lost", "2027-01-20") and ok not in see(a, "--lost", "2027-01-15") and ok not in see(a, "--lost", "2027-01-15,2027-01-20") and ok not in see(full, "--lost", "2027-01-20"))
    check("Q253: 最後のゴトー日の記録がまだ届いていなければ、名指しして止まる", ok not in (o := see(b)) and "--lost 2027-01-29" in o); S.today = lambda: D(2027, 1, 29); check("Q253: その日のうちは、まだ届いていなくてよい", ok in see(b)); S.today = lambda: D(2027, 2, 1)
    check("Q253: 止まる時は、値も合否も出さない", not any(x in see(R, "--go", "--try", t=t) for R, t in ((a, tab), (b, tab), (c, tab), (full, off), (full, one), (full, new)) for x in ("期待値", "k =", "→ お試し", "→ 素の"))); o = see(c, "--lost", "2027-01-15", "--go", "--try").split("== USDJPY 3 分"); check("Q253: 片方の長さだけ読めない日は、読めた長さでは数え、もう片方だけで外す", len(o) == 2 and "3 分 2027-01-15" in o[0] and "5 分 2027-01-15" not in o[0] and "2027-01-15 ずれ 1.50" in o[0] and "2027-01-15" not in o[1] and "k = 0.500" in o[0] and "k = 0.400" in o[1])
    S.today = lambda: D(2027, 3, 8); e, f = feed(days + [D(2027, 3, 5)]), feed(days[:4] + [D(2027, 3, 5)]); check("Q253: 2/26 より後の記録は、数えないし、求めない", ok in (o := see(e)) and "2027-03-05" not in o and ok not in (o := see(f, "--lost", "2027-01-27,2027-01-29")) and "まだ計算しない" in o and "2027-03-05" not in o); S.ARG, S.today = keep
    def pair(order):   # 上と下が、同じ時刻に order の順で届く(9:55:00.1 から 2.5 秒ごとに 8 回)。下の線は動かず、上の線は 2 pip ずつ離れていく
        R = tempfile.mkdtemp(dir=TMP.name); t = [dt.datetime(2027, 1, 8, 9, 55, 0, 100000, tzinfo=F.JST) + dt.timedelta(seconds=2.5 * i) for i in range(8)]; table(R + "/short_fast_demo_20270108_fix.csv", [dict(recv_utc=iso(q), contract="USDJPY|FD|5M|SPREAD|" + x, rate=150, rate_at=iso(q - dt.timedelta(seconds=.1)), strike=round(150 + .02 * i, 2) if x == "HIGH" else 149.9) for i, q in enumerate(t) for x in order]); m, k = S.halves(R, lambda d: True)[0][(D(2027, 1, 8), 5)]; return round(m, 6), k
    check("Q253: 上と下が同じ時刻に届いた時は、届いた順に組にする", (pair(("LOW", "HIGH")), pair(("HIGH", "LOW"))) == ((8, 15), (9, 15)))
def daily():
    d = "2027-01-08"; y = "20270108"; R = make("fx", [D(2027, 1, 8)]); C = make("coin", [D(2027, 1, 8)]); T = [dict(r, trade_id=q + r["trade_id"]) for q, x in (("1", R), ("2", C)) for r in {r["trade_id"]: r for r in F.both(x, "short_trades_demo")}.values()]; H = [dict(r, trade_action_id=q + r["trade_action_id"]) for q, x in (("1", R), ("2", C)) for r in F.read(x + "/short_results_demo.csv")]
    os.remove(R + "/short_trades_demo_b.csv"); table(R + "/short_trades_demo.csv", T); table(R + "/short_results_demo.csv", H); os.replace(f"{C}/short_fast_demo_{y}_crypto.csv", f"{R}/short_fast_demo_{y}_crypto.csv"); fast = f"{R}/short_fast_demo_{y}_fix.csv"; t0 = dt.datetime(2027, 1, 8, 9, 54, 50, tzinfo=F.JST)
    table(fast, F.read(fast) + [dict(recv_utc=iso(t0 + dt.timedelta(seconds=i)), contract=f"USDJPY|FD|{q}|SPREAD|{s}", rate=1, rate_at=iso(t0), strike=1.1) for i in range(60) for q in ("3M", "5M") for s in ("HIGH", "LOW")])
    for k in ("ldn", "fix", "noon", "crypto"): table(f"{R}/short_payouts_demo_{y}_{k}.csv", [dict(day=d, window=k, asset=a, dur=q, type="HIGHLOW", payout_high=1.9, payout_low=1.9) for a in J.YEN + Y.COIN for q in ("1M", "3M", "5M")]); table(f"{R}/short_quotes_demo_{y}_{k}.csv", [dict(day=d, window=k, t_jst=f"{i // 360:02d}:{i // 6 % 60:02d}:{i % 6}0", contract=f"{a}|FD|1M|HIGHLOW|LOW", n=3) for i in range(Y.LONG[k] // 10) for a in (Y.COIN if k == "crypto" else J.YEN)])
    open(R + "/short_runs.csv", "w").write("".join(f"{d}T{a},{d}T{b},{k},0.6,0,ok\n" for k, a, b in (("ldn", "00:55:01", "01:08:20"), ("fix", "09:43:01", "09:59:58"), ("noon", "12:18:01", "12:24:10"), ("crypto", "19:58:01", "20:15:40")))); open(f"{R}/short_demo_{y}.jsonl", "w").write('{"kind": "first", "frame": {}}\n')
    o = said(Y.main, R, d); check("毎朝の確認: 良い日は「なし」 " + o.strip().splitlines()[-1][:200], o.strip().endswith("気になる所: なし")); check("勝ち・不利を出さない", not any(x in o for x in ("勝ち", "不利", "income")))
    table(R + "/short_results_demo.csv", H + [dict(H[0], trade_action_id="990", contract="EURUSD|FD|300S|HIGHLOW|HIGH")]); w = "注文の表に無い短期の取引が、履歴に 1 本ある" in said(Y.main, R, d); open(R + "/mid_trades_demo.csv", "w").write("day,leg,ok,trade_id\n2027-01-08,G,1,990\n")
    check("候補 4〜6 の実測(to_mid.py)が買った取引は、知っている取引として扱う", w and said(Y.main, R, d).strip().endswith("気になる所: なし")); os.remove(R + "/mid_trades_demo.csv"); table(R + "/short_results_demo.csv", H)
    rewrite(f"{R}/short_quotes_demo_{y}_noon.csv", lambda s: "\n".join(s.splitlines()[:40]) + "\n"); os.rename(f"{R}/short_demo_{y}.jsonl", R + "/x"); o = said(Y.main, R, d); check("途切れた窓と、記録(jsonl)の抜けを名指しで出す", "noon: 値が途切れている" in o and "記録(jsonl)が無い" in o and "fix: 値が" not in o); os.rename(R + "/x", f"{R}/short_demo_{y}.jsonl")
    os.remove(f"{R}/short_payouts_demo_{y}_fix.csv"); rewrite(R + "/short_runs.csv", lambda s: "\n".join(x for x in s.splitlines() if ",ldn," not in x) + "\n"); os.remove(R + "/short_results_demo.csv"); o = said(Y.main, R, d); check("倍率の抜け・起動しなかった窓・履歴に無い取引を名指しで出す", all(x in o for x in ("fix: 倍率の記録が無い", "ldn: 起動していない", "fix: 履歴に無い 6 本")))
def ticks():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "deriv"))
    try: import tick_fetch2 as K
    except ImportError as e: return print("飛ばした(公開のティックを取る道具は websockets が要る):", e)
    R = tempfile.mkdtemp(dir=TMP.name); open(R + "/frxUSDJPY.jsonl", "w").write('{"s": "frxUSDJPY", "a": 1, "b": 2, "times": [1], "prices": [150.0]}\n{"s": "frxUSDJPY", "a": 3, "b": 4, "times": [], "prices": [], "error": {"code": "WrongResponse"}}\n{"s": "frxUSDJPY", "a": 7, "b": 8, "times": [], "prices": []}\n{"s": "frxUSDJPY", "a": 5\n')
    check("公開のティック: 取れた窓だけを飛ばし、断られた窓・空だった窓・書きかけの窓は取り直す", K.have(R) == {("frxUSDJPY", 1, 2)}); K = J.deriv(R); check("公開のティック: 断られた窓の行があっても読む", K["USDJPY"] == ([1], [150.0]))
for f in (reader, guard, judge, recount, past, spread, ticks, daily): f()
print("合わなかった数", len(NG), NG); sys.exit(bool(NG))
