"""短期の商品の実測を数える道具(short_files.py・q257_judge.py・short_day.py)の試験。答えの分かっている作り物の記録を一時フォルダーに作り、そのとおりに読むかを見る。外にはつながない。
使い方: python3 -B test_short_tools.py   (数えるのは 1 回だけなので、道具を直した時は、本物の記録に --go を付ける前に必ずこれを通す)
"""
import contextlib, datetime as dt, glob, io, json, os, random, sys, tempfile
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import short_day as Y, short_files as F, q257_judge as J
D = dt.date; TMP = tempfile.TemporaryDirectory(); NG = []; SEC = {"1M": 60, "3M": 180, "5M": 300}
FX = [D(2027, 1, 8), D(2027, 1, 15), D(2027, 1, 29), D(2027, 2, 5), D(2027, 2, 19), D(2027, 2, 25), D(2027, 2, 26)]; CO = [D(2027, 1, 6) + dt.timedelta(days=i) for i in range(26)]
def check(what, ok): print("OK" if ok else "NG", what); ok or NG.append(what)
def iso(t): return t.astimezone(F.UTC).strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (t.microsecond // 1000)
def table(path, rows, name=None):
    h = F.HEAD[name or next(k for k in F.HEAD if os.path.basename(path).startswith(k))]
    with open(path, "w", encoding="utf-8") as f: f.write(",".join(h) + "\n" + "".join(",".join(str(r.get(c, "")) for c in h) + "\n" for r in rows))
def said(f, *a, **k):
    b = io.StringIO(); F.BAD.clear()
    with contextlib.redirect_stdout(b): f(*a, **k)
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
    go = lambda R, kind, **k: said(J.main, R, kind, True, **k); line = lambda o, h: next((x for x in o.splitlines() if x.startswith(h)), "")
    R = make("fx", FX, .1, .05); o = go(R, "fx", ticks=R + "/ticks"); check("Q257 為替: 42 本・D 0.15・0.70 秒・4 つとも ○", "買えた 42 本" in o and "D +0.150" in o and "真ん中 0.70 秒" in o and all("○" in line(o, h) for h in ("(a)", "(b)", "(c)", "(e)")) and "1:0.1500:1.9 3:0.1500:1.9" in o)
    o = said(J.main, R, "fx", False); check("--go が無ければ、ずれ・勝ち・合否を出さない", not any(x in o for x in ("○", "×", "勝ち", "D +", "不利")))
    check("不利 0.40 → (b) だけ ×", "×" in line(o := go(make("fx", FX, .3, .1), "fx"), "(b)") and "○" in line(o, "(a)") and "○" in line(o, "(c)")); check("有利なずれ → (b) ○", "○" in line(go(make("fx", FX, -.1), "fx"), "(b)"))
    check("約定まで 2.5 秒 → (c) ×", "×" in line(go(make("fx", FX, lag=2.5), "fx"), "(c)")); check("長さが 1.5 秒ちがう → (a) ×", "×" in line(go(make("fx", FX, longer=1.5), "fx"), "(a)"))
    check("2 日だけ → 確かめられず", "確かめられず" in go(make("fx", FX[:2]), "fx")); R = make("fx", FX, flip=-1); check("公開の値が逆に動く → (e) ×", "×" in line(go(R, "fx", ticks=R + "/ticks"), "(e)"))
    check("暗号資産: 52 本・D 0.2", "買えた 52 本" in (o := go(make("coin", CO, .2), "coin")) and "D +0.200" in o)
    R = make("fx", FX, .1, .05); T = F.both(R, "short_trades_demo"); T = list({r["trade_id"]: r for r in T}.values()); [r.update(ok=0, trade_id="", strike="", trading_time="", close_time="", http="", note="返事なし(買えたか不明)") for r in T[:5]]; os.remove(R + "/short_trades_demo_b.csv"); table(R + "/short_trades_demo.csv", T); o = go(R, "fx"); check("返事が来なかった 5 本も、履歴から拾って数える", "買えた 42 本" in o and "履歴にあった 5" in o and "D +0.150" in o)
def reader():
    p = TMP.name + "/short_payouts_demo_20270108_fix.csv"; h = ",".join(F.HEAD["short_payouts_demo"]); r = lambda a: f"2027-01-08,fix,09:45:00,{a},1M,HIGHLOW,1.9,1.9,Open,a,b"
    def got(t): F.BAD.clear(); open(p, "w", encoding="utf-8").write(t); return [x["asset"] for x in F.read(p)], F.BAD[os.path.basename(p)]
    good = "\n".join((h, r("A"), r("B"), r("C"))) + "\n"; check("ふつうの表", got(good) == (["A", "B", "C"], (0, False))); check("書きかけの行は飛ばして数える", got(good + r("D")[:30])[0] == ["A", "B", "C"] and F.BAD[os.path.basename(p)][0] == 1)
    check("見出しが消えていても読む", got("\n".join((r("A"), r("B"))) + "\n") == (["A", "B"], (0, True))); check("NUL の塊は行の切れ目", got("\n".join((h, r("A"), r("B")[:20])) + "\0" * 512 + r("C") + "\n")[0] == ["A", "C"]); check("ファイルが無ければ空", F.read(p + "x") == [])
def guard():
    box = TMP.name + "/once"; f = TMP.name + "/data.csv"; open(f, "w").write("x\n"); past, later = D(2026, 12, 1), D(2999, 1, 1); ls = lambda: sorted(os.listdir(box)) if os.path.isdir(box) else []
    def run(first, body):
        b = io.StringIO(); e = None
        with contextlib.redirect_stdout(b):
            try:
                with F.once("t", first, lambda: [f], False, box) as start: body(start)
            except BaseException as x: e = x
        return b.getvalue(), e
    def crash(s): s(); print("半分"); raise ValueError("止まった")
    o, e = run(later, lambda s: (s(), print("値"))); check("決めた日より前は動かない", isinstance(e, SystemExit) and "値" not in o and ls() == []); run(past, crash); check("途中で止まった回は別の名前で残り、数え直せる", ls() == ["t_止まった1.txt"])
    o, e = run(past, lambda s: (s(), print("値 1"))); check("1 回目は、使ったファイルの指紋と一緒に残る", e is None and "値 1" in open(box + "/t.txt", encoding="utf-8").read() and "data.csv " in open(box + "/t.txt", encoding="utf-8").read()); o, e = run(past, lambda s: (s(), print("値 2"))); check("2 回目は動かない", isinstance(e, SystemExit) and "値" not in o.replace("もう数えて", ""))
def daily():
    d = "2027-01-08"; y = "20270108"; R = make("fx", [D(2027, 1, 8)]); C = make("coin", [D(2027, 1, 8)]); T = [dict(r, trade_id=q + r["trade_id"]) for q, x in (("1", R), ("2", C)) for r in {r["trade_id"]: r for r in F.both(x, "short_trades_demo")}.values()]; H = [dict(r, trade_action_id=q + r["trade_action_id"]) for q, x in (("1", R), ("2", C)) for r in F.read(x + "/short_results_demo.csv")]
    os.remove(R + "/short_trades_demo_b.csv"); table(R + "/short_trades_demo.csv", T); table(R + "/short_results_demo.csv", H); os.replace(f"{C}/short_fast_demo_{y}_crypto.csv", f"{R}/short_fast_demo_{y}_crypto.csv"); fast = f"{R}/short_fast_demo_{y}_fix.csv"; t0 = dt.datetime(2027, 1, 8, 9, 54, 50, tzinfo=F.JST)
    table(fast, F.read(fast) + [dict(recv_utc=iso(t0 + dt.timedelta(seconds=i)), contract=f"USDJPY|FD|{q}|SPREAD|{s}", rate=1, rate_at=iso(t0), strike=1.1) for i in range(60) for q in ("3M", "5M") for s in ("HIGH", "LOW")])
    for k in ("ldn", "fix", "noon", "crypto"): table(f"{R}/short_payouts_demo_{y}_{k}.csv", [dict(day=d, window=k, asset=a, dur=q, type="HIGHLOW", payout_high=1.9, payout_low=1.9) for a in J.YEN + Y.COIN for q in ("1M", "3M", "5M")]); table(f"{R}/short_quotes_demo_{y}_{k}.csv", [dict(day=d, window=k, contract=f"{a}|FD|1M|HIGHLOW|LOW", n=3) for a in (Y.COIN if k == "crypto" else J.YEN)])
    open(R + "/short_runs.csv", "w").write("".join(f"{d}T{a},{d}T{b},{k},0.6,0,ok\n" for k, a, b in (("ldn", "00:55:01", "01:05:20"), ("fix", "09:43:01", "09:59:58"), ("noon", "12:18:01", "12:24:10"), ("crypto", "19:58:01", "20:15:40")))); open(f"{R}/short_demo_{y}.jsonl", "w").write('{"kind": "first", "frame": {}}\n')
    o = said(Y.main, R, d); check("毎朝の確認: 良い日は「なし」 " + o.strip().splitlines()[-1][:200], o.strip().endswith("気になる所: なし")); check("勝ち・不利を出さない", not any(x in o for x in ("勝ち", "不利", "income")))
    os.remove(f"{R}/short_payouts_demo_{y}_fix.csv"); rewrite(R + "/short_runs.csv", lambda s: "\n".join(x for x in s.splitlines() if ",ldn," not in x) + "\n"); os.remove(R + "/short_results_demo.csv"); o = said(Y.main, R, d); check("倍率の抜け・起動しなかった窓・履歴に無い取引を名指しで出す", all(x in o for x in ("fix: 倍率の記録が無い", "ldn: 起動していない", "fix: 履歴に無い 6 本")))
for f in (reader, guard, judge, daily): f()
print("合わなかった数", len(NG), NG); sys.exit(bool(NG))
