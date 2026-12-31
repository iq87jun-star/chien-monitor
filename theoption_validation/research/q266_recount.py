#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""台帳 Q266 (L)・(F) と Q276 (ア)・(イ) の数え直し(登録の文だけから作った 2 本目の計算。1 本目の q266_judge.py とは部品も共有しない)。
1 本目を見る前に凍らせた(2026-12-31、sha256 2cc92344ca4d…)。その後に変えたのは、(e) に「一番高い相関が 0.1 に届かなければ、遅れが読めないので満たさない」(追補433)を足したことと、(ア) に表を渡し忘れた時の警告・画面の文だけ。
数えるもの: 業者の値(お試し口座の記録)で判定しても、公開の値(Deriv のティック)と同じ勝ち負けになるか。
  L = Q266 (L) ロンドン 16:02 の戻り   F = Q266 (F) 仲値 9:54:40〜52 の下
  A = Q276 (ア) 窓の始まりの 15 秒      B = Q276 (イ) 同じ形の、公開の値での半年
使い方:
  python3 q266_recount.py L|F|A <お試しの記録のフォルダー> <ティックのフォルダー> [--fxcm 表.npz] [--go]
  python3 q266_recount.py B <ティックのフォルダー> --fxcm 表.npz [--go]
  --go が無ければ、材料がそろっているか(通貨 × 日の数)だけを出す。勝ち負け・値の差・一致は出さない。
  --go は L・F・A が 2027-02-27、B が 2027-07-01(日本の日付)より前は動かない。計算は登録のとおり 1 回だけ。
  --trial は作り物での試し用(日付を見ない)。渡したフォルダーの全部に「作り物.txt」がある時だけ動く。
ファイルは読むだけで、何も書かない。ネットワークには触れない。"""
import argparse, datetime as dt, json, os, re, sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import numpy as np

JST = dt.timezone(dt.timedelta(hours=9)); UTC = dt.timezone.utc
SEVEN = ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "NZDJPY", "EURUSD", "AUDUSD")   # ロンドンの窓に記録する通貨
SIX = tuple(p for p in SEVEN if p != "NZDJPY")                                    # 登録で比べると決めた 6 通貨
YEN = SEVEN[:3]                                                                   # 仲値
FROM, TO = dt.date(2027, 1, 5), dt.date(2027, 2, 26)                              # Q266 と Q276 (ア)
FROM_B, TO_B = dt.date(2027, 1, 4), dt.date(2027, 6, 30)                          # Q276 (イ)
OPEN_DAY = {"L": dt.date(2027, 2, 27), "F": dt.date(2027, 2, 27), "A": dt.date(2027, 2, 27), "B": dt.date(2027, 7, 1)}
OFF_DAYS = {(12, 24), (12, 25), (12, 31), (1, 1)}                                 # Q276: 数えない JST の日付
UNIT = 10 ** 9                                                                    # 値は 10 億倍の整数で持つ
SEC = 10 ** 6                                                                     # 時刻は 100 万分の 1 秒の整数で持つ
NAME = {15: "15 秒", 30: "30 秒", 60: "1 分", 180: "3 分", 300: "5 分"}
CODE = {15: "15S", 30: "30S", 60: "1M", 180: "3M", 300: "5M"}
LAGS = range(-5, 11)                                                              # (ア)(e) で調べる、業者の遅れ(秒)
TICK_COLS = ["recv_utc", "asset", "rate", "rate_at", "n"]
FAST_COLS = ["recv_utc", "contract", "rate", "rate_at", "strike"]
PAY_COLS = ["day", "window", "t_jst", "asset", "dur", "type", "payout_high", "payout_low", "status", "open_time", "cutoff_time"]
SKIPPED = {}                                                                      # 読めなかった行の数


def one_pip(pair): return UNIT // 100 if pair.endswith("JPY") else UNIT // 10000


# ---------------------------------------------------------------- 時刻と暦
def last_sunday(y, m):
    d = dt.date(y, m, 31)   # 3 月と 10 月だけに使う
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def london(d, h, m, s=0):
    """ロンドンの日付と時刻 → 1970 年からの秒"""
    summer = last_sunday(d.year, 3) <= d < last_sunday(d.year, 10)
    return (d - dt.date(1970, 1, 1)).days * 86400 + (h - (1 if summer else 0)) * 3600 + m * 60 + s


def tokyo(d, h, m, s=0): return (d - dt.date(1970, 1, 1)).days * 86400 + (h - 9) * 3600 + m * 60 + s


def jst_date(sec): return dt.date(1970, 1, 1) + dt.timedelta(days=(sec + 9 * 3600) // 86400)


def weekdays(a, b): return [x for x in (a + dt.timedelta(days=i) for i in range((b - a).days + 1)) if x.weekday() < 5]


def bank_closed(d):
    """日本の銀行の休み(2027 年の 1〜3 月に要る分: 土日・年末年始・成人の日・建国記念の日・天皇誕生日・春分の日と、その振替)"""
    def holiday(x):
        if (x.month, x.day) in {(12, 31), (1, 1), (1, 2), (1, 3), (2, 11), (2, 23), (3, 21)}: return True
        return x.month == 1 and x.weekday() == 0 and 8 <= x.day <= 14
    y = d - dt.timedelta(days=1)
    return d.weekday() >= 5 or holiday(d) or (d.weekday() == 0 and holiday(y) and (y.month, y.day) not in {(12, 31), (1, 2), (1, 3)})


def gotobi(a, b):
    """5・10・15・20・25 日と月末。土日と銀行の休みは、直前の営業日へ"""
    out = set()
    for i in range(-10, (b - a).days + 11):
        d = a + dt.timedelta(days=i)
        if d.day in (5, 10, 15, 20, 25) or (d + dt.timedelta(days=1)).day == 1:
            while bank_closed(d): d -= dt.timedelta(days=1)
            out.add(d)
    return sorted(x for x in out if a <= x <= b)


STAMP = re.compile(r"(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)(?:[.,](\d+))?\s*(?:(Z)|([+-])(\d\d):?(\d\d))?$")


def stamp(text):
    """時刻の文字 → 100 万分の 1 秒の整数(UTC)。読めなければ None"""
    m = STAMP.match(text.strip())
    if not m: return None
    try: days = (dt.date(int(m[1]), int(m[2]), int(m[3])) - dt.date(1970, 1, 1)).days
    except ValueError: return None
    sec = days * 86400 + int(m[4]) * 3600 + int(m[5]) * 60 + int(m[6])
    if m[9]: sec -= (1 if m[9] == "+" else -1) * (int(m[10]) * 3600 + int(m[11]) * 60)
    return sec * SEC + int(((m[7] or "") + "000000")[:6])


def price(text):
    try: x = Decimal(str(text).strip())
    except InvalidOperation: return None
    return int((x * UNIT).to_integral_value()) if x.is_finite() and x > 0 else None


# ---------------------------------------------------------------- 読む
class Values:
    """1 つの通貨の値の並び。at(s) = s 以前で一番新しい値(limit 秒より古ければ None)"""
    def __init__(self, t, v, limit, second=None):
        t = np.asarray(t, np.int64); o = np.lexsort((np.arange(len(t)), np.asarray(second if second is not None else np.zeros(len(t)), np.int64), t))
        self.t, self.v, self.limit = t[o], np.asarray(v, np.int64)[o], limit * SEC

    def at(self, sec):
        i = int(np.searchsorted(self.t, sec * SEC, side="right")) - 1
        return None if i < 0 or sec * SEC - int(self.t[i]) > self.limit else int(self.v[i])

    def each(self, secs):
        q = np.asarray(secs, np.int64) * SEC
        if not len(self.t): return np.full(len(q), np.nan)
        i = np.searchsorted(self.t, q, side="right") - 1; ok = (i >= 0) & (q - self.t[np.maximum(i, 0)] <= self.limit)
        return np.where(ok, self.v[np.maximum(i, 0)].astype(float), np.nan)


def lines_of(folder, stem, cols):
    """記録の表の、そろっている行(列の並びの辞書)。書けなかった時の別名「_b」も続けて読む。ファイルが 1 つも無ければ None"""
    out, found = [], False
    for name in (stem + ".csv", stem + "_b.csv"):
        try:
            with open(os.path.join(folder, name), "rb") as f: text = f.read().decode("utf-8-sig", "replace")
        except OSError: continue
        found, head, bad = True, cols, 0
        for line in text.replace("\x00", "\n").splitlines():
            if not line.strip(): continue
            cell = [c.strip().strip('"') for c in line.split(",")]
            if cell[0] == cols[0]:
                if set(cols) <= set(cell): head = cell   # 見出し(列の並びが違っていても名前で読む)
                continue
            if len(cell) == len(head): out.append(dict(zip(head, cell)))
            else: bad += 1
        if bad: SKIPPED[name] = bad
    return out if found else None


def broker(folder, stem, cols, key):
    """業者の値。key(行) = 通貨の名前(使わない行は None)。戻り値 = {通貨: Values}(ファイルが無ければ None)"""
    rows = lines_of(folder, stem, cols)
    if rows is None: return None
    got, bad = {}, 0
    for r in rows:
        pair = key(r)
        if pair is None: continue
        t, v = stamp(r["rate_at"]), price(r["rate"])
        if t is None or v is None: bad += 1; continue
        got.setdefault(pair, []).append((t, v, stamp(r["recv_utc"]) or 0))
    if bad: SKIPPED[stem + "(値か時刻)"] = bad
    return {p: Values([z[0] for z in x], [z[1] for z in x], 5, [z[2] for z in x]) for p, x in got.items()}


def broker_london(folder, day):   # ファイルの日付は、ロンドン 15:57 の時の日本の日付
    return broker(folder, f"short_ticks_demo_{jst_date(london(day, 15, 57)):%Y%m%d}_ldn", TICK_COLS, lambda r: r["asset"] if r["asset"] in SEVEN else None)


def broker_fix(folder, day):      # 1 分と 3 分の素の「下」を 1 つにまとめる
    names = {f"{p}|FD|{d}|HIGHLOW|LOW": p for p in YEN for d in ("1M", "3M")}
    return broker(folder, f"short_fast_demo_{day:%Y%m%d}_fix", FAST_COLS, lambda r: names.get(r["contract"]))


def public(folder, pairs):
    """Deriv の公開のティック(1 行 = 1 つの窓)。窓が重なっていれば合わせる"""
    out = {}
    for p in pairs:
        t, v = [], []; name = f"frx{p}.jsonl"
        try: f = open(os.path.join(folder, name), encoding="utf-8")
        except OSError: out[p] = Values([], [], 20); continue
        with f:
            for line in f:
                if not line.strip(): continue
                try: o = json.loads(line, parse_float=Decimal); a = [int(x) for x in o["times"]]; b = [price(x) for x in o["prices"]]
                except (ValueError, KeyError, TypeError): SKIPPED[name] = SKIPPED.get(name, 0) + 1; continue
                for x, y in zip(a, b):
                    if y is not None: t.append(x * SEC); v.append(y)
        out[p] = Values(t, v, 20)
    return out


class Table:
    """FXCM の 1 分足の始値(買値 + 売値の整数。0.1 pip = 2)。FXCM に無い分(空・範囲の外・Deriv で埋めた分)は None"""
    def __init__(self, path):
        self.o, self.s, self.t0 = {}, {}, 0
        if path:
            with np.load(path) as z:
                self.t0 = int(z["t0"])
                for p in SIX:
                    if p + "_o" in z.files: self.o[p] = z[p + "_o"]
                    if p + "_s" in z.files: self.s[p] = z[p + "_s"]

    def open(self, pair, sec):
        a, i = self.o.get(pair), sec // 60 - self.t0
        if a is None or not 0 <= i < len(a) or a[i] <= 0 or pair in self.s and self.s[pair][i] != 1: return None
        return int(a[i])


def multipliers(folder, files, durs, pairs, sides):
    """一覧の素の上下の倍率。戻り値 = ({(通貨, 長さ): [倍率…]}, 一覧のあった日の数)"""
    out, days = {}, 0
    for stem in files:
        rows = lines_of(folder, stem, PAY_COLS)
        if not rows: continue
        days += 1
        for r in rows:
            if r["type"] != "HIGHLOW" or r["asset"] not in pairs or r["dur"] not in durs: continue
            for s in sides:
                try: x = Decimal(r[s])
                except InvalidOperation: continue
                if x.is_finite() and x > 0: out.setdefault((r["asset"], r["dur"]), []).append(Fraction(x))
    return out, days


def middle(x):
    x = sorted(x); n = len(x)
    return None if not n else (x[(n - 1) // 2] + x[n // 2]) / 2


# ---------------------------------------------------------------- 数える
class Count:
    """1 つの長さの集計。1 回ごと → 通貨 × 日の平均 → 全部の平均"""
    def __init__(self): self.d = {}

    def add(self, pair, day, side, brk, pub):   # brk・pub = (買う時の値, 判定の時の値)
        need = one_pip(pair) // 10; a, b = side * (brk[1] - brk[0]), side * (pub[1] - pub[0])
        self.d.setdefault((pair, day), []).append((Fraction(a - b, one_pip(pair)), a >= need, b >= need))

    def mean(self, f):
        x = [Fraction(sum(f(e) for e in z)) / len(z) for z in self.d.values()]
        return sum(x) / len(x) if x else None

    @property
    def n(self): return sum(len(z) for z in self.d.values())
    def total(self, f): return sum(int(f(e)) for z in self.d.values() for e in z)
    def gap(self): return self.mean(lambda e: e[0])
    def rate_gap(self): return self.mean(lambda e: int(e[1]) - int(e[2]))
    def same(self): return self.mean(lambda e: int(e[1] == e[2]))

    def head(self):
        return (f"通貨×日 {len(self.d)}・回 {self.n}・業者の勝ち {self.total(lambda e: e[1])}・公開の勝ち {self.total(lambda e: e[2])}・一致 {self.total(lambda e: e[1] == e[2])}"
                + (f"・勝率 業者 {float(self.mean(lambda e: int(e[1]))) * 100:.3f}% 公開 {float(self.mean(lambda e: int(e[2]))) * 100:.3f}%" if self.d else ""))


def walk(kind, folder, pub, table):
    """数える回を 1 つずつ返す: (通貨, 日, 長さ, 向き, (業者の買う時, 判定の時), (公開の買う時, 判定の時))。
    向き = +1 / −1 / 0(0.1 pip 動いていない)/ None(向きの値が無い)。値が無い所は None"""
    if kind == "F": days, pairs, lens, buys = gotobi(FROM, TO), YEN, (15, 30, 60, 180), range(40, 53)
    elif kind == "L": days, pairs, lens, buys = weekdays(FROM, TO), SIX, (30, 60, 300), (0, 3, 5, 10)
    else: days, pairs, lens, buys = weekdays(FROM, TO), SIX, (15,), (20, 25, 30)
    for d in days:
        brk = (broker_fix if kind == "F" else broker_london)(folder, d)
        if brk is None: continue
        for p in pairs:
            b = brk.get(p) or Values([], [], 5)
            if kind == "F": start, side = tokyo(d, 9, 54), -1
            elif kind == "L":
                start = london(d, 16, 2); a, c = pub[p].at(london(d, 15, 45)), pub[p].at(start)
                side = None if a is None or c is None else -turn(c - a, one_pip(p) // 10)
            else:
                start = london(d, 15, 57); side = lead(p, d, pub, table)
                if (jst_date(start).month, jst_date(start).day) in OFF_DAYS: continue
            for n in lens:
                for x in buys: s = start + x; yield p, d, n, side, (b.at(s), b.at(s + n)), (pub[p].at(s), pub[p].at(s + n))


def turn(move, need): return 0 if abs(move) < need else 1 if move > 0 else -1


def lead(p, d, pub, table):
    """Q276 の向き: ロンドン 15:42 → 15:57。FXCM の始値が両方あればそれ、無ければ両方とも Deriv のティック"""
    t = london(d, 15, 42), london(d, 15, 57); a, b = (table.open(p, x) for x in t)
    if a is not None and b is not None: return turn(b - a, 2)
    a, b = (pub[p].at(x) for x in t)
    return None if a is None or b is None else turn(b - a, one_pip(p) // 10)


def lag_table(folder, pub):
    """1 秒ごとの動きの相関。通貨 × 日ごとに、公開の s 秒の動きと、業者の s + k 秒の動きの相関を出し、平均する"""
    got = []
    for d in weekdays(FROM, TO):
        brk = broker_london(folder, d)
        for p in SIX:
            if not brk or p not in brk: continue
            secs = np.arange(london(d, 15, 57), london(d, 16, 8) + 1); b, q = np.diff(brk[p].each(secs)), np.diff(pub[p].each(secs)); row = []
            for k in LAGS:
                x, y = (q[:len(q) - k], b[k:]) if k >= 0 else (q[-k:], b[:k]); ok = ~np.isnan(x) & ~np.isnan(y); x, y = x[ok], y[ok]
                row.append(float(np.corrcoef(x, y)[0, 1]) if len(x) >= 60 and x.std() > 0 and y.std() > 0 else np.nan)
            if not np.isnan(row).any(): got.append(row)
    return (np.mean(got, axis=0), len(got)) if got else (None, 0)


# ---------------------------------------------------------------- 出す
def mark(ok): return "○" if ok else "×"
def num(x, k=1, digits=4, sign="+"): return "なし" if x is None else f"{float(x * k):{sign}.{digits}f}"


def ready(kind, folder, pub, table):
    """材料がそろっているか。値があるかどうかだけを見て、数だけを出す"""
    have, lens = {}, {"L": (30, 60, 300), "F": (30, 60, 180), "A": (15,)}[kind]
    for p, d, n, side, b, q in walk(kind, folder, pub, table):
        if side is not None and None not in b + q: have.setdefault(n, set()).add((p, d))
    days = gotobi(FROM, TO) if kind == "F" else weekdays(FROM, TO); need = 24 if kind == "F" else 150; files = pay_files(kind)
    gone = [d for d in days if (broker_fix if kind == "F" else broker_london)(folder, d) is None]; _, lists = multipliers(folder, files, (), (), ())
    print(f"値の記録のある日 {len(days) - len(gone)}/{len(days)}・倍率の一覧のある日 {lists}/{len(files)}" + ("・記録の無い日 " + " ".join(f"{d.month}/{d.day}" for d in gone) if gone else ""))
    print("値がそろう通貨×日(" + str(need) + " 要る): " + "・".join(f"{NAME[n]} {len(have.get(n, ()))}" for n in lens))
    print("材料:", "足りている" if all(len(have.get(n, ())) >= need for n in lens) and lists else "足りない", "(勝ち負けは --go の時だけ数える)")


def pay_files(kind):
    if kind == "F": return [f"short_payouts_demo_{d:%Y%m%d}_fix" for d in weekdays(FROM, TO)]
    return [f"short_payouts_demo_{jst_date(london(d, 15, 57)):%Y%m%d}_ldn" for d in weekdays(FROM, TO)]


def judge_q266(kind, folder, pub):
    """Q266 (L)・(F)"""
    counts = {n: Count() for n in ((30, 60, 300) if kind == "L" else (15, 30, 60, 180))}; need, line_b = (150, -3) if kind == "L" else (24, -5)
    for p, d, n, side, b, q in walk(kind, folder, pub, None):
        if side and None not in b + q: counts[n].add(p, d, side, b, q)
    pay, days = multipliers(folder, pay_files(kind), set(CODE.values()), SIX if kind == "L" else YEN, ("payout_high", "payout_low") if kind == "L" else ("payout_low",)); verdict = {}
    for n, c in counts.items():
        m = middle([x for (p, dur), z in pay.items() if dur == CODE[n] for x in z]); g, r, s = c.gap(), c.rate_gap(), c.same(); print(f"[{NAME[n]}] {c.head()}")
        if n == 15: print(f"  (並べるだけ)G {num(g)} pip・勝率の差 {num(r, 100, 3)}pt・一致 {num(s, 100, 3, '')}%・倍率の真ん中 {num(m, 1, 4, '')}"); continue
        line_c, line_d = {30: 80, 60: 85}.get(n, 90), Fraction(190 if n == 30 else 185, 100)
        ok = [g is not None and g >= Fraction(-1, 10), r is not None and r * 100 >= line_b, s is not None and s * 100 >= line_c, m is not None and m >= line_d]
        print(f"  (a) G の平均 {num(g)} pip(−0.1 以上)→ {mark(ok[0])}"); print(f"  (b) 勝率の差 {num(r, 100, 3)}pt(−{-line_b} 以上)→ {mark(ok[1])}")
        print(f"  (c) 勝ち負けの一致 {num(s, 100, 3, '')}%({line_c} 以上)→ {mark(ok[2])}"); print(f"  (d) 倍率の真ん中 {num(m, 1, 4, '')}({float(line_d):.2f} 以上)→ {mark(ok[3])}")
        verdict[n] = "確かめられず" if len(c.d) < need else "合格" if all(ok) else "不合格"
        print(f"  {NAME[n]}の判定: {verdict[n]}" + (f"(通貨×日が {need} に届かない)" if len(c.d) < need else ""))
    bad = [n for n in verdict if verdict[n] != "合格"]
    print(f"倍率の一覧 {days} 日分"); print("全体の判定:", "合格" if not bad else f"合格(ただし {NAME[bad[0]]}は使わない)" if len(bad) == 1 else "確かめられず" if all(verdict[n] == "確かめられず" for n in bad) else "不合格")


def judge_a(folder, pub, table):
    """Q276 (ア)"""
    c = Count()
    for p, d, n, side, b, q in walk("A", folder, pub, table):
        if side and None not in b + q: c.add(p, d, side, b, q)
    pay, days = multipliers(folder, pay_files("A"), ("15S",), SEVEN, ("payout_high", "payout_low")); m = {p: middle(pay.get((p, "15S"), [])) for p in SEVEN}; g, r, s = c.gap(), c.rate_gap(), c.same(); cor, pairs = lag_table(folder, pub)
    best = None if cor is None else LAGS[int(np.argmax(cor))]; print(f"[15 秒] {c.head()}")
    ok = [g is not None and g >= Fraction(-5, 100), r is not None and r * 100 >= -2, s is not None and s * 100 >= 85, all(x is not None and x >= Fraction(195, 100) for x in m.values()), best in (0, 1) and float(np.max(cor)) >= .1]
    print(f"  (a) G の平均 {num(g)} pip(−0.05 以上)→ {mark(ok[0])}"); print(f"  (b) 勝率の差 {num(r, 100, 3)}pt(−2 以上)→ {mark(ok[1])}"); print(f"  (c) 勝ち負けの一致 {num(s, 100, 3, '')}%(85 以上)→ {mark(ok[2])}")
    print("  (d) 15 秒の倍率の真ん中(どれも 1.95 以上): " + "・".join(f"{p} {num(x, 1, 4, '')}" for p, x in m.items()) + f"(一覧 {days} 日分)→ {mark(ok[3])}")
    print("  (e) 1 秒ごとの動きの相関が一番高い業者の遅れ " + ("なし" if best is None else f"{best} 秒") + f"(0〜1 秒。負 = 業者が先)→ {mark(ok[4])}")
    if cor is not None: print("      遅れごと: " + "・".join(f"{k} 秒 {x:.3f}" for k, x in zip(LAGS, cor) if -3 <= k <= 5) + f"(通貨×日 {pairs})")
    print("全体の判定:", "確かめられず(通貨×日が 150 に届かない)" if len(c.d) < 150 else "合格" if all(ok) else "不合格")


def q276_b(pub, table, go):
    """Q276 (イ)。1 日の値 = その日の全部の回の「勝ち − 分岐」の平均"""
    days, have, wins, n = {}, {}, 0, 0; every = weekdays(FROM_B, TO_B); even = {p: 1 / Fraction(205 if p == "USDJPY" else 200, 100) for p in SIX}
    for d in every:
        start = london(d, 15, 57); j = jst_date(start)
        if (j.month, j.day) in OFF_DAYS: continue
        for p in SIX:
            side = lead(p, d, pub, table)
            for x in (20, 25, 30):
                a, b = pub[p].at(start + x), pub[p].at(start + x + 15)
                if side is None or a is None or b is None: continue
                have.setdefault(d, set()).add(p)
                if go and side: w = side * (b - a) >= one_pip(p) // 10; wins += w; n += 1; days.setdefault(d, []).append(int(w) - even[p])
    if not go:
        print(f"値がそろう日 {len(have)}/{len(every)}(100 要る)・通貨×日 {sum(map(len, have.values()))}/{len(every) * len(SIX)}"); print("材料:", "足りている" if len(have) >= 100 else "足りない", "(勝ち負けは --go の時だけ数える)"); return
    v = [sum(z) / len(z) for z in days.values()]; m = sum(v) / len(v) if v else None; ok = m is not None and m * 100 >= 2
    print(f"[15 秒] 日 {len(v)}・回 {n}・勝ち {wins}" + (f"・勝率 {100 * wins / n:.3f}%" if n else "")); print(f"  日の値の平均 {num(m, 100, 3)}pt(+2 以上)→ {mark(ok)}"); print(f"  日の数 {len(v)}(100 以上)→ {mark(len(v) >= 100)}")
    print("全体の判定:", "確かめられず(日が 100 に届かない)" if len(v) < 100 else "合格" if ok else "不合格")


def main(argv=None):
    try: sys.stdout.reconfigure(errors="replace")
    except AttributeError: pass
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("kind", choices="LFAB"); a.add_argument("folders", nargs="+"); a.add_argument("--fxcm"); a.add_argument("--go", action="store_true"); a.add_argument("--trial", action="store_true"); a = a.parse_args(argv)
    if len(a.folders) != (1 if a.kind == "B" else 2): sys.exit("フォルダーの数が違う: L・F・A は「お試しの記録 ティック」、B は「ティック」")
    if a.kind == "B" and not a.fxcm: sys.exit("B には --fxcm 表.npz が要る")
    for x in a.folders:
        if not os.path.isdir(x): sys.exit("フォルダーが無い: " + os.path.basename(os.path.normpath(x)))
    if a.trial:
        if not all(os.path.exists(os.path.join(x, "作り物.txt")) for x in a.folders): sys.exit("--trial は、「作り物.txt」を置いた作り物のフォルダーでだけ使える")
        print("(作り物での試し)")
    elif a.go and dt.datetime.now(JST).date() < OPEN_DAY[a.kind]: sys.exit(f"まだ数えない: {OPEN_DAY[a.kind]} から")
    print({"L": "Q266 (L) ロンドン 16:02 の戻り", "F": "Q266 (F) 仲値の直前の下", "A": "Q276 (ア) 窓の始まりの 15 秒", "B": "Q276 (イ) 窓の始まりの 15 秒、公開の値"}[a.kind], "%s〜%s" % ((FROM_B, TO_B) if a.kind == "B" else (FROM, TO)))
    if a.kind == "A" and not a.fxcm: print("★ --fxcm が無い: 向きを全部 Deriv のティックで決めている(登録の文では、FXCM に無い分だけ)")
    pub, table = public(a.folders[-1], YEN if a.kind == "F" else SIX), Table(a.fxcm if a.kind in "AB" else None)
    if a.kind == "B": q276_b(pub, table, a.go)
    elif not a.go: ready(a.kind, a.folders[0], pub, table)
    elif a.kind == "A": judge_a(a.folders[0], pub, table)
    else: judge_q266(a.kind, a.folders[0], pub)
    if SKIPPED: print("読めなくて飛ばした行: " + "・".join(f"{k} {v}" for k, v in sorted(SKIPPED.items())))


if __name__ == "__main__": main()
