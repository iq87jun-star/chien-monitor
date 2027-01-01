#!/usr/bin/env python3
"""週次突合の紙上追跡(Q032・Q037・Q082・Q087・Q135・Q151)を、FXCM の 1 分足の中値で 2026-09-01 から数え直す。発注はしない。
使い方: python3 -I weekly_tracking.py <FXCM の置き場({PAIR}_年_週.csv.gz。2026 年からを読む)> <記録のリポジトリ(nk_runup_log.csv と live_trades_real.csv のある所)>
最後に q303_forward.py(Q303 = 2027-01-04 からの値だけの見張り。EURUSD と USDCAD のファイルが要る)も呼ぶ
決まり(登録の文面のとおり。時刻は UTC、JST − 9 時間):
  値 = その分の始値の中値(無ければ 5 分後までの最初の足)。判定 06:00 JST = 20:59 の終値(無ければ 5 分前まで)。同値は負け。
  Q032 月曜 07:00 JST の EURJPY・AUDJPY・NZDJPY の上(判定は翌 06:00)。建ては 07:07(市場が開いた後)。RSI(14) は平日 20:59 の終値の日足、金曜の終値まで(Wilder、2026-08 から助走)
  Q037 水曜 07:05 JST に円クロス 6 通貨の上。条件 = 07:00 の値 < 06:00 の値。日ごとの勝率の平均で見る
  Q082 火〜木 08:00 JST の EURAUD の下。条件 = 04:00 → 08:00 に EURAUD が上げ、AUDUSD が下げた。判定は翌 06:00
  Q087 仲値の実取引を、nk_runup_log の値 → 建て値の向き(上げ / 下げ)で分ける
  Q135 夜の USDJPY(火〜金 00:00・02:00・05:00 JST の上、直前 4 時間に下げた日)を、下げが 0.05% 未満か以上かで分ける
  Q151 夜の USDJPY 02:00・05:00(下げた日)を、直近 30 暦日の同じ窓(UTC の月〜木の全日・条件なし・同値は除く。12 日に満たなければ数えない。q150 と同じ)の上げの割合が 0.40 未満か以上かで分ける
"""
import sys, os, csv, gzip, glob, collections, datetime as dt
sys.dont_write_bytecode = True
F, REC = sys.argv[1:3]; START = dt.date(2026, 9, 1); H = dt.timedelta(hours=1); M = dt.timedelta(minutes=1)
def load(p):
    o, c = {}, {}
    for f in glob.glob(f"{F}/{p}_202[6-9]_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(f, "rt")):
                try: t = dt.datetime.strptime(r[0][:16], "%m/%d/%Y %H:%M")
                except ValueError: continue
                o[t] = (float(r[1]) + float(r[5])) / 2; c[t] = (float(r[4]) + float(r[8])) / 2
        except (OSError, EOFError): print("読めない:", os.path.basename(f))
    return o, c
RAW = {p: load(p) for p in ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "NZDJPY", "EURAUD", "AUDUSD", "USDCHF", "USDCAD")}
def look(p, t, k):   # k = 0: t 以後 5 分の最初の始値、1: t 以前 5 分の最後の終値
    for i in range(6):
        v = RAW[p][k].get(t + i * M if k == 0 else t - i * M)
        if v is not None: return v
def px(p, t, k=0):
    if p in ("CHFJPY", "CADJPY"):
        a, b = look("USDJPY", t, k), look("USDCHF" if p == "CHFJPY" else "USDCAD", t, k); return a / b if a and b else None
    return look(p, t, k)
END = max(t for t in RAW["USDJPY"][0]); days = [START + dt.timedelta(i) for i in range((END.date() - START).days + 1)]
def at(d, h, m=0): return dt.datetime(d.year, d.month, d.day, h, m)    # d = UTC の日付
def close(p, d): return px(p, at(d, 20, 59), 1)
def show(name, g):
    for k in sorted(g): w, n = sum(g[k]), len(g[k]); print(f"{name} | {k} | {w} 勝 {n - w} 敗 | {100 * w / n:.1f}%")
def hol(d): return (d.month, d.day) in ((12, 25), (1, 1), (12, 24), (12, 31))
print("値の最後:", END, "UTC")
def rsi(p, d):   # d の終値まで
    cl = [x for x in (close(p, dt.date(2026, 8, 3) + dt.timedelta(i)) for i in range((d - dt.date(2026, 8, 3)).days + 1) if (dt.date(2026, 8, 3) + dt.timedelta(i)).weekday() < 5) if x]
    ag = al = 0.0
    for i in range(1, len(cl)):
        ch = cl[i] - cl[i - 1]; g, l = max(ch, 0), max(-ch, 0)
        if i <= 14: ag += g / 14; al += l / 14
        else: ag = (ag * 13 + g) / 14; al = (al * 13 + l) / 14
    return None if len(cl) < 15 else 100 - 100 / (1 + ag / al)
g = collections.defaultdict(list)
for d in days:
    if d.weekday() != 6 or hol(d + dt.timedelta(1)): continue
    for p in ("EURJPY", "AUDJPY", "NZDJPY"):
        e, x, r = px(p, at(d, 22, 7)), close(p, d + dt.timedelta(1)), rsi(p, d - dt.timedelta(2))
        if None not in (e, x, r): g["RSI 60 以上" if r >= 60 else "RSI 60 未満"].append(x > e)
show("Q032", g)
g = collections.defaultdict(list)
for d in days:
    if d.weekday() != 1: continue
    for p in ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "CHFJPY", "CADJPY"):
        a, b, e, x = close(p, d), px(p, at(d, 22)), px(p, at(d, 22, 5)), close(p, d + dt.timedelta(1))
        if None not in (a, b, e, x) and b < a: g[d].append(x > e)
n = sum(map(len, g.values())); w = sum(map(sum, g.values()))
if n: print(f"Q037 | {len(g)} 日 {n} 本 {w} 勝 | 本ごと {100 * w / n:.1f}% | 日の平均 {100 * sum(sum(v) / len(v) for v in g.values()) / len(g):.1f}%")
g = collections.defaultdict(list)
for d in days:
    if d.weekday() not in (0, 1, 2): continue
    v = [px("EURAUD", at(d, 19)), px("EURAUD", at(d, 23)), px("AUDUSD", at(d, 19)), px("AUDUSD", at(d, 23)), close("EURAUD", d + dt.timedelta(1))]
    if None not in v and v[1] > v[0]: g["豪ドル安が主因" if v[3] < v[2] else "そのほか"].append(v[4] < v[1])
show("Q082", g)
run = {(r["date"], r["pair"]): r for r in csv.DictReader(open(f"{REC}/nk_runup_log.csv", encoding="utf-8-sig"))} if os.path.exists(f"{REC}/nk_runup_log.csv") else {}
g = collections.defaultdict(list)
for r in csv.DictReader(open(f"{REC}/live_trades_real.csv", encoding="utf-8-sig")):
    t = r["start_time"]; k = (t[:10], r["asset"])
    if t[11:13] == "00" and k in run:
        pre = [float(v) for v in run[k].values() if v and v.replace(".", "", 1).replace("-", "", 1).isdigit()][1]   # 数字の列は rate_0930・rate_pre(09:54 台)・pip の順
        g["発注の直前に上げ" if float(r["strike"]) > pre else "発注の直前に下げ(同値を含む)"].append(float(r["income"]) > 0)
show("Q087", g)
q135, q151 = collections.defaultdict(list), collections.defaultdict(list); W = {15: "00:00", 17: "02:00", 20: "05:00"}
def up(d, h):
    e, x = px("USDJPY", at(d, h)), close("USDJPY", d); return None if None in (e, x) or round(e, 3) == round(x, 3) else x > e
for d in days:
    if d.weekday() > 3: continue
    for h in W:
        a, e, x = px("USDJPY", at(d, h) - 4 * H), px("USDJPY", at(d, h)), close("USDJPY", d)
        if None in (a, e, x) or e >= a: continue
        q135["下げ 0.05% 未満" if (1 - e / a) * 1e4 < 5 else "下げ 0.05% 以上"].append(x > e)
        if h != 15 and d >= dt.date(2026, 12, 1):
            s = [u for u in (up(d - dt.timedelta(i), h) for i in range(1, 31) if (d - dt.timedelta(i)).weekday() < 4) if u is not None]
            if len(s) >= 12: q151["割合 0.40 未満" if sum(s) / len(s) < 0.40 else "割合 0.40 以上"].append(x > e)
show("Q135", q135); show("Q151(12 月から)", q151)
import subprocess
r = subprocess.run([sys.executable, "-I", "-B", os.path.join(os.path.dirname(os.path.abspath(__file__)), "q303_forward.py"), F, sys.argv[3] if len(sys.argv) > 3 else "-"], capture_output=True, text=True); print("== Q303", r.stdout or r.stderr[-400:], sep="\n")
