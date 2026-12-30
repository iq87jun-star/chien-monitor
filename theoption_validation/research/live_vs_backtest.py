#!/usr/bin/env python3
"""本番の取引を、検証と同じ数え方の勝ち負けと 1 本ずつ比べる(Q231 の粗探しで出た問い「負けが多いのは運か、約定のせいか」)。
使い方: python3 -I -B live_vs_backtest.py <live_entries_real.csv> <live_trades_real.csv> <FXCM 1 分足の場所> [<nk_runup_log.csv>]
数え方(計算の前に決めた):
- 検証の数え方 = 建て値は脚の定刻の分の始値、判定値は判定の分の始値(冬の 21:00 UTC は直前の分の終値。rate_audit.py と同じ)。どちらも FXCM の中値。同値は負け。
- 実際 = 業者の記録の勝ち負け。食い違いを 2 つに分ける: 「建て」= 実際の建て値を FXCM の判定値と比べただけで結果が変わる本、「判定」= 残り(業者の判定値の違い)。
- 今も続けている脚 = 月曜 07:00 の 3 本と EURGBP 23:00 を除いた全部。
- 建てのずれ(pip)= 実際の建て値 − 定刻の値を、買った向きに不利な方をプラスにそろえたもの。
1 回目の結果を見た後に足した分け方: 「今の決まりでも買う本」= 今も続けている脚から、いまなら見送る本を除いたもの(4 つ目の引数がある時だけ)。
- AUDJPY 02:00 = 直前 4 時間に下げた日だけ(v1.48)。FXCM の 13:00 と 17:00 UTC の始値で見る。
- 仲値 = 直前の上げ(本番の記録 nk_runup_log.csv)か、前の米国の取引日の S&P500 の上げ(calendars/gspc_daily.json)が 1 つはある本だけ(v1.27)。
- 2026-12-10 から後の本は、本番が今の決まりで買っているので、全部「買う本」(見直さない)。決まりが変わったら、この分け方も直す。
- 時刻の表(LEG)に無い脚は数えずに名前を出す。月末の脚(_ME・_MP)だけは、定刻を正時とみなす。
- 「15 年の検証の取り方」= q125_legs_15y.py とまったく同じ読み方: 06:00 の判定は 20:59 の始値、小数 3 桁(円の通貨以外は 5 桁)に丸めて比べ、AUDJPY・EURAUD・EURGBP も 2 通貨から作る。
- 見込みの勝ち数 = 脚ごとの 15 年の検証の勝率を足したもの。「以下の確率」は 1 本ずつ別々とした計算で、同じ日の重なりを数えない。
金額は出さない(本数・勝率・pip だけ)。"""
import sys, os, csv, gzip, glob, json, statistics, math, datetime as dt
E, T, M = sys.argv[1:4]; RUN = sys.argv[4] if len(sys.argv) > 4 else None
LEG = {"_N6": "07:00", "_NK": "09:55", "AUDJPY_02": "02:00", "EURJPY_02": "02:00", "GBPJPY_02": "02:00", "EURJPY_05": "05:00", "GBPJPY_05": "05:00", "EURJPY_00": "00:00", "GBPJPY_00": "00:00",
       "USDJPY_00": "00:00", "USDJPY_02": "02:00", "USDJPY_05": "05:00", "EURGBP_N6L": "23:00", "EURAUD_08": "08:00"}
STOPPED = ("_N6", "EURGBP_N6L"); is_ = lambda s, k: s == k or (k[0] == "_" and s.endswith(k))
RULES_LIVE = dt.datetime(2026, 12, 10)      # この時刻(UTC)から後は、本番が今の決まり(v1.27・v1.48)で買っている
WIN15 = {"_NK": .643, "_MP": .762, "USDCHF_ME": .647, "_ME": .642, "AUDJPY_02": .606, "USDJPY": .594, "EURJPY_00": .573, "EURJPY_02": .595, "EURJPY_05": .581, "GBPJPY_00": .595, "GBPJPY_02": .575, "GBPJPY_05": .592, "EURAUD": .575}      # Q231 の賭けの並びの勝率
SYN = {"CHFJPY": ("USDJPY", "USDCHF", "/"), "CADJPY": ("USDJPY", "USDCAD", "/"), "NZDJPY": ("NZDUSD", "USDJPY", "*")}
fx = {}
def load(p):
    if p not in fx:
        fx[p] = {}
        for f in glob.glob("%s/%s_2026_*.csv.gz" % (M, p)) + glob.glob("%s/%s_2027_*.csv.gz" % (M, p)):
            for r in csv.reader(gzip.open(f, "rt")):
                if r and r[0][:1].isdigit(): fx[p][dt.datetime.strptime(r[0][:16], "%m/%d/%Y %H:%M")] = ((float(r[1]) + float(r[5])) / 2, (float(r[4]) + float(r[8])) / 2)
    return fx[p]
S15 = dict(SYN, AUDJPY=("AUDUSD", "USDJPY", "*"), EURAUD=("EURUSD", "AUDUSD", "/"), EURGBP=("EURUSD", "GBPUSD", "/"))
def bar(p, k, syn=SYN):
    if p in syn:
        a, b, op = syn[p]; x, y = load(a).get(k), load(b).get(k)
        return None if not x or not y else tuple(x[i] / y[i] if op == "/" else x[i] * y[i] for i in (0, 1))
    return load(p).get(k)
def open15(p, t, step):      # 15 年の検証の取り方の値(始値。無ければ step 分ずつずらす)
    for i in range(3 if step > 0 else 5):
        v = bar(p, t + dt.timedelta(minutes=i * step), S15)
        if v: return round(v[0], 3 if p.endswith("JPY") else 5)
P = lambda s: dt.datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")
if RUN:
    up = {(r["date"], r["pair"]): r["up"] == "True" for r in csv.DictReader(open(RUN, encoding="utf-8-sig"))}
    g = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "calendars", "gspc_daily.json")))["chart"]["result"][0]
    C = [((dt.datetime(1970, 1, 1) + dt.timedelta(seconds=t)).date().isoformat(), c) for t, c in zip(g["timestamp"], g["indicators"]["quote"][0]["close"]) if c]
def spx(day): z = [c for d, c in C if d < day][-2:]; assert (dt.date.fromisoformat(day) - dt.date.fromisoformat([d for d, _ in C if d < day][-1])).days <= 5, "S&P500 の値が古い: " + day; return z[1] > z[0]
def today(s, p, sch):      # 今の決まりでも買うか(None = 分からない)
    if sch >= RULES_LIVE: return True
    if s == "AUDJPY_02": a, b = bar(p, sch - dt.timedelta(hours=4)), bar(p, sch); return b[0] < a[0] if a and b else None
    if s.endswith("_NK"): d = sch.date().isoformat(); return None if (d, p) not in up else up[(d, p)] or spx(d)
    return True
sid = {r["trade_id"].strip(): r["strategy_id"] for r in csv.DictReader(open(E, encoding="utf-8-sig")) if r["trade_id"].strip()}
lost = {(r["date"], r["pair"], r["contract"]): r["strategy_id"] for r in csv.DictReader(open(E, encoding="utf-8-sig")) if "返事なし" in (r["note"] or "")}   # to_live 1.64: 返事が届かず番号の無い注文
rows, miss, unknown = [], [], []
for r in csv.DictReader(open(T, encoding="utf-8-sig")):
    if r["status"] != "Closed": continue
    t0, t1 = P(r["start_time"]), P(r["expiration_time"]); p = r["asset"]; j = t0 + dt.timedelta(hours=9); s = sid.get(r["trade_action_id"].strip()) or lost.get((j.date().isoformat(), p, r["contract"]), ""); at = next((v for k, v in LEG.items() if is_(s, k)), None)
    if at is None and not s.endswith(("_ME", "_MP")): unknown.append((s or "脚の名前なし", r["start_time"][:16])); continue
    h, m = map(int, at.split(":")) if at else ((j + dt.timedelta(minutes=30)).hour, 0); sch = j.replace(hour=h, minute=m, second=0)
    if sch > j + dt.timedelta(minutes=5): sch -= dt.timedelta(days=1)
    if sch < j - dt.timedelta(hours=12): sch += dt.timedelta(days=1)
    late = (j - sch).total_seconds(); assert -120 <= late < 3600, (s, r["start_time"], late); sch -= dt.timedelta(hours=9)
    b0 = bar(p, sch); b1 = bar(p, t1 - dt.timedelta(minutes=1)) if t1.hour == 21 else bar(p, t1)
    if not b0 or not b1: miss.append((s, r["start_time"][:16])); continue
    x0, x1 = b0[0], b1[1] if t1.hour == 21 else b1[0]; sg = 1 if r["selection"].lower() == "high" else -1; st = float(r["strike"]); pip = .01 if p.endswith("JPY") else .0001; live = not any(is_(s, k) for k in STOPPED)
    y0, y1 = open15(p, sch, 1), open15(p, t1 - dt.timedelta(minutes=1), -1) if t1.hour == 21 else open15(p, t1, 1)
    rows.append(dict(b15=sg * (y1 - y0) > 0, s=s, live=live, now=live and RUN and today(s, p, sch), kind="仲値" if s.endswith("_NK") else "月末" if s.endswith(("_ME", "_MP")) else "月曜" if s.endswith("_N6") else "EURGBP 23:00" if s == "EURGBP_N6L" else "EURAUD" if s == "EURAUD_08" else "夜の円",
                     bt=sg * (x1 - x0) > 0, mid=sg * (x1 - st) > 0, win=float(r["income"]) > 0, slip=sg * (st - x0) / pip, late=late, when=r["start_time"][:16], edge=abs(x1 - x0) / pip))
print("取引 %d 本、比べられた %d 本、外部の値なし %s" % (len(rows) + len(miss), len(rows), miss or "なし"))
if unknown: print("時刻の表に無い脚(数えていない。LEG に足す):", unknown)
def line(n, R):
    if not R: return
    k = len(R); b, w = sum(r["bt"] for r in R), sum(r["win"] for r in R); a1 = [r for r in R if r["bt"] != r["mid"]]; a2 = [r for r in R if r["mid"] != r["win"]]
    sl = [r["slip"] for r in R]; se = statistics.stdev(sl) / math.sqrt(k) if k > 1 else float("nan")
    print("| %s | %d | %d(%.1f%%) | %d(%.1f%%) | 検証だけ勝ち %d・実際だけ勝ち %d | 建て %d・判定 %d | %+.2f(標準誤差 %.2f) | %d 秒 |" % (n, k, b, 100 * b / k, w, 100 * w / k, sum(r["bt"] and not r["win"] for r in R), sum(r["win"] and not r["bt"] for r in R), len(a1), len(a2), statistics.mean(sl), se, statistics.median(r["late"] for r in R)))
print("| 脚 | 本 | 検証の数え方の勝ち | 実際の勝ち | 食い違い | 食い違いのもと | 建てのずれ pip(不利がプラス) | 遅れの中央 |\n|---|---|---|---|---|---|---|---|")
LIVE = [r for r in rows if r["live"]]; NOW = [r for r in LIVE if r["now"]]
line("全部", rows); line("今も続けている脚", LIVE); line("うち、今の決まりでも買う本", NOW); line("うち、今の決まりなら見送る本", [r for r in LIVE if RUN and r["now"] is False])
for g_ in ("仲値", "夜の円", "EURAUD", "月末", "月曜", "EURGBP 23:00"): line(g_, [r for r in rows if r["kind"] == g_])
for r in rows:
    if r["bt"] != r["win"]: print("  食い違い: %s %s 検証 %s・実際 %s、建てのずれ %+.2f pip、定刻からの値動き %.2f pip%s" % (r["when"], r["s"], "勝" if r["bt"] else "負", "勝" if r["win"] else "負", r["slip"], r["edge"], "、今の決まりなら見送る" if RUN and r["now"] is False else ""))
for n, R in (("今も続けている脚", LIVE), ("今の決まりでも買う本", NOW)):
    if R: print("15 年の検証の取り方では: %s %d 本 = %d 勝(上の数え方 %d 勝・実際 %d 勝)。上の数え方と違う本: %s" % (n, len(R), sum(r["b15"] for r in R), sum(r["bt"] for r in R), sum(r["win"] for r in R), [(r["when"], r["s"]) for r in R if r["b15"] != r["bt"]] or "なし"))
if RUN:
    if any(r["now"] is None for r in LIVE): print("  今の決まりが分からない本:", [(r["when"], r["s"]) for r in LIVE if r["now"] is None])
    d = [1.0]; b, w = sum(r["bt"] for r in NOW), sum(r["win"] for r in NOW)
    for r in NOW: q = next(v for k, v in WIN15.items() if is_(r["s"], k) or r["s"].startswith(k)); d = [(d[i] * (1 - q) if i < len(d) else 0) + (d[i - 1] * q if i else 0) for i in range(len(d) + 1)]
    ex = sum(i * v for i, v in enumerate(d)); print("今の決まりでも買う %d 本: 見込み %.1f 勝(%.1f%%)、検証の数え方 %d 勝(それ以下の確率 %.0f%%)、実際 %d 勝(それ以下の確率 %.0f%%)" % (len(NOW), ex, 100 * ex / len(NOW), b, 100 * sum(d[:b + 1]), w, 100 * sum(d[:w + 1])))
    print("動きが 1 pip 未満の僅差: %d 本" % sum(r["edge"] < 1 for r in NOW))
