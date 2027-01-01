"""q306_demo_mid.py(お試し口座の H・A・G の記録を読む道具)の試験。答えの分かっている作り物の記録だけを使う。公開の値は偽物(本物の読み方は q303_forward.py の側で確かめてある)。
使い方: python3 -B test_q306_demo_mid.py   (judge は脚ごとに 1 回だけなので、道具を直した時は、本物の記録に --go を付ける前に必ずこれを通す)
"""
import collections, contextlib, datetime as dt, io, os, subprocess, sys, tempfile, types
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q306_demo_mid as Q, short_files as F
D, S = dt.date, lambda x: dt.timedelta(seconds=x); TMP = tempfile.TemporaryDirectory(); NG = []; ALL = {k: [d for d in (D(2027, 1, 12) + dt.timedelta(i) for i in range(140)) if Q.planned(k, d)] for k in Q.LEG}
def check(what, ok): print("OK" if ok else "NG", what); ok or NG.append(what)
iso = lambda t: t.astimezone(F.UTC).strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (t.microsecond // 1000)
def said(f, *a, **k):
    b = io.StringIO(); F.BAD.clear(); r = None
    with contextlib.redirect_stdout(b):
        try: r = f(*a, **k)
        except SystemExit as e: print("止まった:", e)
    return r, b.getvalue()
def put(path, name, rows): h = F.HEAD[name]; open(path, "w", encoding="utf-8").write(",".join(h) + "\n" + "".join(",".join(str(r.get(c, "")) for c in h) + "\n" for r in rows))
KIND = {"断": [("", "213", 1), ("", "213", 1), ("時間切れ", "", 0)], "量": [("", "210", 1)], "倍": [("倍率が 1.85", "", 0)], "商": [("判定の時刻が合う商品が無い", "", 0)], "受": [("受付が Suspended", "", 0)], "不": [("返事なし(買えたか不明)", "", 1)], "条": [("条件に合わない日(直前に下げていない)", "", 0)],
        "値": [("値が届かず、業者の時計との差が分からない", "", 0)], "線": [("送れなかった", "", 1), ("送れなかった", "", 1), ("時間切れ", "", 0)], "止": [("off のファイルがある", "", 0)], "下": [("", "213", 1), ("倍率が 1.85", "", 0)],
        "番": [("返事なし(番号 999 の意味が分からない。買えたか不明)", "999", 1)], "途": [("", "213", 1), ("業者の時計との差が 3.4 秒", "", 0)], "閉": [("", "213", 1), ("受付が Cut Off", "", 0)], "過": [("時間を過ぎている", "", 0)], "重": [("条件に合わない日(直前に下げていない)", "", 0), ("時間を過ぎている", "", 0)]}
def make(leg, kinds, own=1.0, pub=1.0, lag=.5, pay="1.9", sub="b", days=None):
    """kinds = 1 日 1 文字(買 = 買えた、無 = 買えたが履歴に無い、得 = 返事なしだが履歴にある、復 = 送った後に止まり、後の起動が履歴で見つけて行を足した、二 = 2 本買えた、ほかは KIND)。own・pub = 業者と公開の動き(買い手から見た pip。関数なら日の番号から)。戻り値 = (記録の置き場, 偽の公開の値)"""
    R = tempfile.mkdtemp(dir=TMP.name); open(os.path.join(R, F.MADE), "w").close(); L = Q.LEG[leg]; T, H = [], []; X = types.SimpleNamespace(v=collections.defaultdict(lambda: -1), wide=collections.defaultdict(bool), end=0); val = lambda x, i: x(i) if callable(x) else x; s = 1 if L["up"] else -1
    for i, (d, k) in enumerate(zip(days or ALL[leg], kinds)):
        a, j = Q.at(d, L["z"], *L["at"]), Q.at(d, L["z"], *L["judge"]); o, p = val(own, i), val(pub, i); n = 500 + 10 * i; side = "HIGH" if L["up"] else "LOW"; name = f"{L['p']}|{'FD|5M' if leg == 'G' else 'FE|1H'}|HIGHLOW|{side}"; X.v[FQ.at(d, L["z"], *L["at"])] = 27000; X.v[FQ.at(d, L["z"], *L["judge"])] = 27000 + s * round(p * 20); X.end = FQ.at(d, L["z"], *L["judge"]) + 3
        base = {"day": a.astimezone(F.JST).date(), "local_day": d, "leg": leg, "contract": name, "clock_off_s": .2}; w = (a + S(.3)).astimezone(F.JST).strftime("%H:%M:%S.300")
        for m in range({"買": 1, "無": 1, "得": 1, "復": 1, "二": 2}.get(k, 0)):
            f = a + S(val(lag, i)); T.append(dict(base, **{"try": m + 1, "send_jst": w, "http": 200, "ok": int(k not in "得復"), "trade_id": "" if k in "得復" else n + m, "note": "返事なし(買えたか不明)" if k == "得" else "返事なし(注文の表に無い取引が、履歴で見つかった)" if k == "復" else "", "trading_time": iso(a + S(9))}))
            if k != "無": H.append(dict(trade_action_id=n + m, contract=name.replace("5M", "300S"), amount=1000, payout_multiplier=val(pay, i) if m == 0 else "1.85", strike="1.35000", expiration_strike=f"{1.35 + s * o * 1e-4:.6f}", income=0, status="Closed", start_time=iso(f), expiration_time=iso(f + S(300) if leg == "G" else j)))
        for m, (note, code, went) in enumerate(KIND.get(k, [])): T.append(dict(base, **{"try": m + went, "send_jst": w if went else "", "codes": code, "ok": 0, "note": note}))
    put(R + "/mid_trades_demo.csv", "mid_trades_demo", T); put(R + "/mid_results_demo.csv", "mid_results_demo", H); return R, X
FQ = types.ModuleType("q303_forward"); FQ.at = lambda d, z, h, m: int(Q.at(d, z, h, m).timestamp()) // 60; sys.modules["q303_forward"] = FQ
def judge(leg, kinds, edit=None, over=True, **k):
    R, X = make(leg, kinds, **k); edit and edit(R, X); FQ.Px = lambda p, a, b: X; r, o = said(Q.judge, leg, R, "f", "-", go=True, trial=True, final=True, today=D(2027, 6, 1)); z = o.split("(a)〜(d) = ")[1][:7] if "(a)〜(d) = " in o else ""; return r, z, o
def table():
    for k, w in zip("買無得二断量倍商受不条重値線止下復番途閉過", ("買えた", "買えた", "返事なし", "買えた", "断られた", "断られた", "倍率・商品", "倍率・商品", "倍率・商品", "返事なし", "条件", "条件", "こちら", "こちら", "こちら", "倍率・商品", "返事なし", "返事なし", "断られた", "倍率・商品", "こちら")): check(f"1 日の分け方 {k} = {w}", [x[0] for x in Q.table(make("H", k)[0])["H"].values()] == [w])
    T = Q.table(make("H", "買条値断線倍不止商")[0]); check("数える日 = 業者の側の答えが出た日だけ", [ALL["H"].index(d) for d in Q.counted("H", T)] == [0, 3, 5, 6, 8])
    check("買う予定の日: H は月の最後の平日を除く平日、A は金曜、G は月〜木", len(ALL["H"]) == 95 and D(2027, 1, 29) not in ALL["H"] and D(2027, 5, 31) not in ALL["H"] and D(2027, 1, 28) in ALL["H"] and {d.weekday() for d in ALL["A"]} == {4} and len(ALL["A"]) == 20 and {d.weekday() for d in ALL["G"]} == {0, 1, 2, 3} and len(ALL["G"]) == 80)
def lines():
    J = lambda *a, **k: judge(*a, **k)[:2]
    for leg, n, a, f in (("H", 20, 2, 3), ("G", 20, 2, 3), ("A", 12, 1, 2)):
        check(f"{leg}: 全部買えて同じ動き → 合格", J(leg, "買" * n) == ("合格", "○・○・○・○")); check(f"{leg} (a) 商品・倍率が理由の日 {a} 日まで ○、{a + 1} 日は ×", J(leg, "倍" * a + "買" * (n - a))[1][0] == "○" and J(leg, "商" * (a + 1) + "買" * (n - a - 1)) [0:1] == ("不合格",))
        check(f"{leg} (d) 勝ち負けの食い違い {f} 本まで ○、{f + 1} 本は ×", J(leg, "買" * n, own=lambda i: 0. if i < f else 1., pub=lambda i: .1 if i < f else 1.)[1][6] == "○" and J(leg, "買" * n, own=lambda i: 0. if i <= f else 1., pub=lambda i: .1 if i <= f else 1.)[1][6] == "×")
    check("(b) 1.8995 倍は ○、1.8994 倍が 1 本あれば ×", J("H", "買" * 20, pay=lambda i: "1.8995")[1][2] == "○" and J("H", "買" * 20, pay=lambda i: "1.8994" if i == 7 else "1.9") == ("不合格", "○・×・○・○"))
    check("(b) 履歴に無い取引や、倍率の欄が空の取引があれば ?", J("H", "無" + "買" * 19) == ("確かめられず", "○・?・○・○") and J("H", "買" * 20, pay=lambda i: "" if i == 3 else "1.9") == ("確かめられず", "○・?・○・○")); live = lambda st: lambda R, X: put(R + "/live_trades_demo.csv", "live_trades_demo", [dict(trade_action_id=i, payout_multiplier="1.9", strike="1.35000", expiration_strike="1.34990", status=st, start_time=iso(Q.at(ALL["H"][0], Q.NY, 11, 55) + S(1)), expiration_time=iso(Q.at(ALL["H"][0], Q.NY, 12, 0)), contract="USDCAD|FE|1H|HIGHLOW|LOW") for i in (500, 9999)])
    check("(b) 履歴の表に無い取引は、to_live.py の写しから番号で拾う(終わった取引だけ)", J("H", "無" + "買" * 19, edit=live("Closed")) == ("合格", "○・○・○・○") and J("H", "無" + "買" * 19, edit=live("Open"))[1][2] == "?"); check("返事が無かった注文は、写しからも、銘柄・向き・時刻で拾う(結果の表にあればそちらを使う。よその時刻の取引は当てない)", judge("H", "不" + "買" * 19, edit=live("Closed"))[2].count("買えた 20 日") == 1 and judge("H", "不" + "買" * 19, edit=live("Open"))[2].count("買えた 19 日") == 1 and judge("H", "買不" + "買" * 18, edit=live("Closed"))[2].count("買えた 19 日") == 1 and "{1.9: 20}" not in judge("H", "得" + "買" * 19, edit=live("Closed"), pay=lambda i: "1.85" if i == 0 else "1.9")[2]); check("(b) 2 本買えた日の 2 本目が 1.85 倍でも ×", J("H", "二" + "買" * 19)[1][2] == "×")
    check("(c) 送った日の 8 割ちょうどは ○、足りなければ ×", J("H", "断" * 4 + "買" * 16)[1][4] == "○" and J("H", "量" * 5 + "買" * 15)[1][4] == "×"); check("(c) 全部断られた脚は「不合格」", J("H", "断" * 20) == ("不合格", "○・?・×・?") and J("G", "量" * 20)[0] == "不合格" and J("A", "不" * 12)[0] == "不合格")
    check("(c) 1 本だけ 40 秒かかっても、真ん中で見る", J("H", "買" * 20, lag=lambda i: 40. if i == 3 else .5)[1][4] == "○"); check("(c) 約定までの真ん中 3.0 秒は ○、3.1 秒は ×", J("H", "買" * 20, lag=3.)[1][4] == "○" and J("H", "買" * 20, lag=3.1)[1][4] == "×"); check("(c) 約定の時刻は履歴の値だけ(返事の時刻 9 秒は使わない)", J("H", "無" * 11 + "買" * 9)[1] == "○・?・○・?"); check("(c) 出し直す間に倍率が下がった日は (a) に数え、送った日にも入れる", J("H", "下" * 2 + "買" * 18)[1] == "○・○・○・○" and J("H", "下下断断断" + "買" * 15)[1][4] == "×"); check("(c) 断られた後に時計の差で止まった日・意味の分からない番号の日は「送ったが買えなかった日」、後から見つかった取引は「買えた日」", J("H", "途番" * 2 + "買" * 16)[1][4] == "○" and J("H", "途番" * 2 + "閉" + "買" * 15)[1][4] == "×" and J("H", "復" * 4 + "途番" * 2 + "買" * 12) == ("合格", "○・○・○・○"))
    check("(d) 不利の平均ちょうど 0.20 は ○、0.25 は ×、得な時は ○", J("A", "買" * 12, own=.5, pub=.7)[1][6] == "○" and J("H", "買" * 20, own=.75, pub=1.)[1][6] == "×" and J("H", "買" * 20, own=3., pub=1.)[1][6] == "○"); check("(d) G は上がる向きで数える", J("G", "買" * 20, own=.5, pub=.7)[1][6] == "○" and J("G", "買" * 20, own=-.5, pub=.5)[1][6] == "×")
    check("(d) 使える本数は 8 割ちょうど(16 本)で ○、15 本で ?", J("H", "断" * 4 + "買" * 16)[1][6] == "○" and J("H", "倍" * 1 + "断" * 4 + "買" * 15)[1][6] == "?"); w = lambda R, X: X.wide.update({FQ.at(d, Q.NY, 11, 55): True for d in ALL["H"][:5]}); check("(d) 値幅が広い回は数えない", J("H", "買" * 20, edit=w)[1][6] == "?")
    check("返事が無くても、履歴で買えていれば買えた日", J("H", "得" * 5 + "買" * 15) == ("合格", "○・○・○・○") and J("G", "得" * 5 + "買" * 15) == ("合格", "○・○・○・○")); r, z, o = judge("H", "得" + "買" * 19, lag=lambda i: -12 if i == 0 else .5); check("返事なしに当てるのは、狙った時刻の 10 秒前から(12 秒前は当てない)", "買えた 19 日" in o)
    first = lambda R, X: put(R + "/mid_results_demo.csv", "mid_results_demo", (lambda z: [dict(z[0], trade_action_id=9, start_time=iso(Q.at(ALL["H"][0], Q.NY, 11, 55) + S(200)), payout_multiplier="1.85")] + z)(F.both(R, "mid_results_demo"))); check("返事なしに当たる取引が 2 つあれば、早いほう", J("H", "得" + "買" * 19, edit=first) == ("合格", "○・○・○・○"))
    check("H 12 日(A 8 日)に届かなければ「確かめられず」(× があっても)", J("H", "倍" * 3 + "買" * 8)[0] == "確かめられず" and J("A", "買" * 7)[0] == "確かめられず" and J("H", "買" * 12)[0] == "合格" and J("A", "買" * 8)[0] == "合格"); check("21 日目からは見ない", J("H", "買" * 20 + "倍" * 10) == ("合格", "○・○・○・○"))
    check("数えない日(条件・こちら・出ていかなかった注文)は答えに響かない", J("G", "条値線止" * 5 + "買" * 20) == ("合格", "○・○・○・○")); o = judge("G", "条値線" + "買" * 20)[2]; check("並べるだけの数と、213 の注意が残る", "業者の値での勝ち 20 / 20 本" in o and "時計の差 +0.20〜+0.20 秒" in o and "'条件': 1" in o and "213" in o)
def stops():
    R, X = make("H", "買" * 20); FQ.Px = lambda p, a, b: X; keep = F.once; box = tempfile.mkdtemp(dir=TMP.name); F.once = lambda n, first, files, **k: keep(n, D(2026, 1, 1), files, folder=box, **k); run = lambda *a, **k: said(Q.judge, "H", R, "f", "-", *a, **k)
    try:
        end, X.end = X.end, X.end - 60 * 24; r, o = run(go=True, final=True); check("公開の値が最後の日まで無ければ、印を付けずに止まる", r is None and "届いていない" in o and not os.listdir(box)); X.end = end
        k = FQ.at(ALL["H"][4], Q.NY, 12, 0); v, X.v[k] = X.v[k], -1; r, o = run(go=True); check("途中の値が無い時も、--final が無ければ止まり、日付を言う", r is None and str(ALL["H"][4]) in o and not os.listdir(box)); X.v[k] = v
        r, o = run(); check("--go が無ければ数えない", r is None and "--go" in o and not os.listdir(box)); r, o = run(go=True); check("そろえば 1 回だけ数える", r == "合格" and os.listdir(box) == ["q306_H.txt"] and "答え: H は 合格" in open(box + "/q306_H.txt", encoding="utf-8").read()); r, o = run(go=True); check("2 回目は止まる", r is None and "もう数えてある" in o)
        R2, X2 = make("H", "買" * 19); FQ.Px = lambda p, a, b: X2; f = lambda t, R=R2: said(Q.judge, "H", R, "f", "-", go=True, today=t); check("日数が足りない間は止まり、5/31 の後は数える", "まだ数えない: 数える日 19 / 20" in f(D(2027, 5, 31))[1] and "もう数えてある" in f(D(2027, 6, 1))[1]); check("記録の置き場を間違えた時は、1 回を使わない", "数える日が 1 日も無い" in f(D(2027, 6, 1), box)[1])
    finally: F.once = keep
    os.remove(R + "/" + F.MADE); FQ.Px = lambda p, a, b: X; check("--try は、作り物の印がある置き場でだけ動く", "止まった" in said(Q.judge, "H", R, "f", "-", go=True, trial=True)[1]); o = said(Q.summary, make("H", "買" * 20 + "商" * 5)[0])[1]; check("sum は、決めた日数だけで (a)(b)(c) を出し、(d) と勝ち負けは出さない", "数える日 25 / 20" in o and "(a) 商品と倍率 ○" in o and "勝ち " not in o and "業者の値 " not in o)
def daily():
    def one(s, kinds, edit=None, now=None, leg="H", runs=None, **k):
        """s(日本の日付)の 1 日ぶん。窓ごとに起動 1 回と値を作る"""
        d0 = D.fromisoformat(s); R, X = make(leg, kinds, **k); y = s.replace("-", ""); J = lambda d, z, h, m: Q.at(d, z, h, m).astimezone(F.JST).replace(tzinfo=None); W = []
        for win in ("list", "nyn", "l13"):
            for d in (d0 - Q.ONE, d0):
                z, a, b = Q.SPAN[win]
                for t0, t1 in ([(dt.datetime(d.year, d.month, d.day, h, 0, 20), dt.datetime(d.year, d.month, d.day, h, 2, 10)) for h in (0, 1)] if win == "list" else [(J(d, z, *a), J(d, z, *b))]):
                    if t0.date() == d0 and d.weekday() in ((1, 2, 3, 4, 5) if win == "list" else range(5)) and d <= (Q.LIST_END if win == "list" else Q.BUY[1]): W.append([win, t0, t1, "0"])
        runs and runs(W); open(R + "/mid_runs.csv", "w", encoding="utf-8").write("".join(f"{(t0 - S(90)).isoformat()},{(t1 + S(40)).isoformat()},{w},0.1,{c},最後の言葉\n" for w, t0, t1, c in W)); L = []
        for w, t0, t1, c in W:
            if w == "list": L += [dict(day=s, window="list", t_jst=t1.strftime("%H:%M:%S"), asset="USDJPY")] * 626
            else: p = Q.LEG["H" if w == "nyn" else "A"]["p"]; put(R + f"/mid_ticks_demo_{y}_{w}.csv", "mid_ticks_demo", [dict(recv_utc=(t0 + S(i) - dt.timedelta(hours=9)).strftime("%Y-%m-%dT%H:%M:%S.000"), asset=p, rate=1.35, n=1) for i in range(int((t1 - t0).total_seconds()))])
        put(R + f"/mid_list_demo_{y}.csv", "mid_list_demo", L); edit and edit(R, y); return said(Q.day, R, s, now or dt.datetime(2027, 7, 1, tzinfo=F.JST))
    h = "2027-01-13"; good = lambda **k: one(h, "買", leg="H", **k)   # 1/13 の朝 = 現地 1/12 の H。夜の G は「条件に合わない日」にする
    def both(R, y): a = F.both(R, "mid_trades_demo"); b = F.both(make("G", "条条")[0], "mid_trades_demo"); put(R + "/mid_trades_demo.csv", "mid_trades_demo", a + b)
    plus = lambda f: (lambda R, y: (both(R, y), f(R, y))); rep = lambda name, a, b: plus(lambda R, y: (lambda p: open(p, "r+", encoding="utf-8").write(open(p, encoding="utf-8").read().replace(a, b)))(f"{R}/{name}"))
    r, o = good(edit=both); check("何も無い日は「なし」", r == []); check("朝は、まだ終わっていない夜の窓を見ない", one(h, "買", now=dt.datetime(2027, 1, 13, 7, 0, tzinfo=F.JST))[0] == [] and "l13" not in one(h, "買", now=dt.datetime(2027, 1, 13, 7, 0, tzinfo=F.JST))[1]); check("勝ち負けと値のずれは出さない", "勝" not in o and "pip" not in o)
    def has(what, word, **k): r = good(**dict(dict(edit=both), **k))[0]; check(f"名前が出る: {what}", len(r) == 1 and word in r[0])
    r = good(edit=both, runs=lambda W: W.pop(2))[0]; check("名前が出る: 起動の行が無いのに、注文の行がある日", len(r) == 2 and "nyn 01:44: 起動していない" in r[0] and r[1].startswith("H: 起動の行は無いが、注文の表には行がある(買えた、送った 1 回)")); r = one(h, "", edit=both, runs=lambda W: W.pop(2))[0]; check("名前が出る: 起動していない", len(r) == 1 and "nyn 01:44: 起動していない" in r[0]); has("約定が遅い", "約定が遅い(狙った時刻の 41 秒後)", lag=41.); has("約定が早すぎる", "約定が早すぎる(狙った時刻の 5 秒前)", lag=-5.); check("約定が 1 秒早いだけなら言わない", good(edit=both, lag=-1.)[0] == []); check("約定が 10 秒までなら言わない", good(edit=both, lag=10.)[0] == []); has("途中で終わった窓", "途中で終わった", runs=lambda W: W[2].__setitem__(2, W[2][2] - S(60))); has("番号が 0 でない", "番号 5(つながらない)", runs=lambda W: W[2].__setitem__(3, "5")); has("1 回目だけ落ちて、2 回目は遅れて始まった", "番号 8", runs=lambda W: (W.append([*W[2][:3], "8"]), W[2].__setitem__(1, W[2][1] + S(480)))); has("うまく動いた後の回が落ちた", "番号 5", runs=lambda W: W.append([W[2][0], W[2][1] + S(480), W[2][2] + S(90), "5"])); has("遅れて始まった", "遅れて始まった", runs=lambda W: W[2].__setitem__(1, W[2][1] + S(150)))
    def moved(R, y): L = open(R + "/mid_runs.csv", encoding="utf-8").read().splitlines(); open(R + "/mid_runs.csv", "w", encoding="utf-8").write("\n".join(L[:-1]) + "\n"); open(R + "/mid_runs_b.csv", "w", encoding="utf-8").write(L[-1] + "\n")
    check("起動の表に書けなかった回は、控え(_b)から読む", good(edit=plus(moved))[0] == []); has("一覧が途中まで", "番号 13(商品の一覧が途中まで", runs=lambda W: W[0].__setitem__(3, "13"))
    has("履歴の倍率が低い", "確定の倍率が 1.85", pay="1.85"); has("判定の時刻が違う", "判定の時刻が決まりと違う", edit=rep("mid_results_demo.csv", "T17:00:00", "T18:00:00")); has("履歴に無い", "履歴の表に無い", edit=plus(lambda R, y: put(R + "/mid_results_demo.csv", "mid_results_demo", [])))
    has("一覧が短い", "商品の一覧が 3 行", edit=plus(lambda R, y: put(R + f"/mid_list_demo_{y}.csv", "mid_list_demo", [dict(day=h, window="list", t_jst="00:02:10", asset="A")] * 3 + [dict(day=h, window="list", t_jst="01:02:10", asset="A")] * 626))); has("値が少ない", "値が届いた秒が少ない", edit=plus(lambda R, y: put(R + f"/mid_ticks_demo_{y}_nyn.csv", "mid_ticks_demo", [dict(recv_utc="2027-01-12T16:45:01.000", asset="USDCAD")])))
    has("知らない取引", "注文の表に無い取引が、履歴の表に 1 本", edit=plus(lambda R, y: put(R + "/mid_results_demo.csv", "mid_results_demo", F.both(R, "mid_results_demo") + [dict(F.both(R, "mid_results_demo")[0], trade_action_id=77)]))); jl = lambda t: plus(lambda R, y: open(R + f"/mid_demo_{y}.jsonl", "w").write(t)); has("買う所の失敗", "つまずいた", edit=jl('{"kind": "error", "frame": "buy IndexError()"}\n')); has("履歴の返事", "history_raw", edit=jl('{"kind": "history_raw", "frame": {}}\n')); has("通信の失敗", "通信の失敗 2 回", edit=plus(lambda R, y: open(R + f"/mid_demo_{y}.jsonl", "w").write('{"kind": "error"}\n' * 2 + '{"kind": "buy"}\n')))
    r = one(h, "断", edit=both, runs=lambda W: W.append([W[2][0], W[2][1] + S(480), W[2][2] + S(90), "5"]))[0]; check("後の回が落ちても、うまく動いた回の中身を見る", len(r) == 2 and "断られた" in " ".join(r))
    r = one(h, "値", edit=both, runs=lambda W: W[2].__setitem__(3, "8"))[0]; check("うまく終わった回が無い窓でも、注文の答えは言う", len(r) == 2 and "番号 8" in r[0] and r[1].startswith("H: こちら(値が届かず")); r = one(h, "", edit=both, runs=lambda W: W[2].__setitem__(3, "11"))[0]; check("始まらずに終わった回は、番号だけを言う", len(r) == 1 and "番号 11" in r[0]); r = one(h, "買", edit=plus(lambda R, y: put(R + "/mid_results_demo.csv", "mid_results_demo", [dict(F.both(R, "mid_results_demo")[0], payout_multiplier="1.85")])), runs=lambda W: W[2].__setitem__(3, "5"))[0]; check("うまく終わった回が無い窓でも、買えた取引の倍率を見る", any("確定の倍率が 1.85" in x for x in r))
    few = lambda R, y: put(R + f"/mid_ticks_demo_{y}_nyn.csv", "mid_ticks_demo", [dict(recv_utc="2027-01-12T16:45:01.000", asset="USDCAD")]); tiny = lambda R, y: put(R + f"/mid_list_demo_{y}.csv", "mid_list_demo", [dict(day=h, window="list", t_jst=f"0{i}:02:10", asset="A") for i in (0, 1) for _ in range(3 if i == 0 else 626)])
    def late(code): return lambda W: W[2].__setitem__(slice(None), [W[2][0], W[2][1] + S(200), W[2][2] - S(300), code])   # 遅れて始まり、早く終わった回
    for what, want, k in (("値が少なく、遅れて始まり、早く終わった", 1, dict(edit=plus(few), runs=late("4"))), ("一覧が短い", 1, dict(edit=plus(tiny), runs=lambda W: W[0].__setitem__(3, "13"))), ("値が少なく、遅れて始まり、早く終わった(番号は 0)", 3, dict(edit=plus(few), runs=late("0")))): r = good(**k)[0]; check(f"番号が 0 でない回は、番号だけを言う: {what}", len(r) == want and (want > 1 or "番号" in r[0]))
    r = good(edit=plus(few), runs=lambda W: W.append([W[2][0], W[2][1] + S(480), W[2][2] + S(90), "5"]))[0]; check("後の回が落ちても、うまく動いた回の値の数を見る", len(r) == 2 and "番号 5" in r[0] and "値が届いた秒が少ない" in r[1])
    for k, w in (("断", "断られた(時間切れ)"), ("倍", "倍率・商品(倍率が 1.85)"), ("不", "返事なし"), ("線", "こちら(時間切れ)"), ("止", "off のファイル")): r = one(h, k, edit=both)[0]; check(f"名前が出る: 注文の答え {k}", len(r) == 1 and w in r[0])
    check("返事が無くても買えていた取引は「知らない取引」にしない", one(h, "得", edit=both)[0] == ["H: 返事なし(返事なし(買えたか不明))"]); r = one(h, "二", edit=both)[0]; check("名前が出る: 同じ日に 2 本", any("同じ日に 2 本" in x for x in r)); check("名前が出る: 注文の行が無い日", any("G: 注文の表に行が無い" in x for x in good()[0]))
def command():
    """画面から動かす形。日付を 2 つ渡せば 2 つとも見る。日付が無ければ使い方を出す"""
    R, X = make("H", "買買"); r, o = said(Q.days, R, "2027-01-13", "2027-01-14", now=dt.datetime(2027, 7, 1, tzinfo=F.JST)); check("日付を 2 つ渡すと、2 つとも見る", len(r) == 2 and all(any("起動していない" in y for y in x) for x in r) and o.index("2027-01-13") < o.index("2027-01-14") and o.count("気になる所:") == 2)
    run = lambda *a: subprocess.run([sys.executable, "-B", Q.__file__, *a], capture_output=True, text=True); a, b = run("day", R), run("day", R, "2020-01-07", "2020-01-08"); check("画面から: 日付が無ければ使い方、2 つなら 2 つとも", a.returncode != 0 and "使い方" in a.stderr and b.returncode == 0 and b.stdout.count("気になる所:") == 2 and "2020-01-07" in b.stdout and "2020-01-08" in b.stdout)
if __name__ == "__main__":
    command(); table(); lines(); stops(); daily(); print("\n全部 OK" if not NG else f"\nNG {len(NG)} 個: " + " / ".join(NG)); sys.exit(bool(NG))
