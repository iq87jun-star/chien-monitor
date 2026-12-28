#!/usr/bin/env python3
"""Q225: FXCM の 1 分足で数えた条件・勝ち負けが、Deriv 自身の 1 分足で数えても同じかの測り(新しい賭けではない)。登録文面(ideas.csv の Q225)どおり。
読むもの(全部読むだけ。ネットワークは使わない。金額の列は取り出さない・書かない):
  --fxcm・--fxcm-old   FXCM の 1 分足 <PAIR>_<年>_<週>.csv.gz(UTC、足の始まりの時刻。時刻の欄の先頭 16 文字で引く。列 1 = 買値の始値、列 5 = 売値の始値)
  --deriv              Deriv の公開の 1 分足 <SYMBOL>/<YYYY-MM-DD>.json.gz(その UTC の日の {epoch, open, high, low, close}。.none = サーバーが何も返さなかった日)
  --trades             デモの約定の記録 deriv_trades.csv(date・leg・symbol・contract_type・duration_min・t_buy_utc・spot・ref_spot・contract_id の有無・status・note だけ)
  --ticks              保存済みのティックの窓 <SYMBOL>_<始まり>_<終わり>.json(校正 (k7) 用)
  --quotes・--fix-quotes・--calendars   公開の提示の記録 2 つと暦。省くとこのファイルの隣(deriv/・calendars/)を読む
  --ops                本番 to_live.py のある場所((D) のゴトー日を本番の is_gotobi で数える時に渡す)
手順(文面の順): 0a 取り込みの点検と固定 → 0b 時刻合わせの門 → 0c 本数の段と暦の下書きの数 → 0d 校正 (k1)〜(k5)(k7) → 形ごとの主の計算(答え・ぎりぎり・印・並べる表)。
使い方: python3 -I -B q225_fxcm_vs_deriv.py --fxcm <FXCM(2016〜)> --deriv <Deriv の 1 分足> --trades <deriv_trades.csv> --ticks <ティックの窓> --out <出力フォルダ> --forms A
  --forms は A,B,C,D から選ぶ(登録は形ごとに 1 回だけ計算する。その形に要る通貨の取り込みが済んで固定してから指定する。順は A → D → C → B)。
  --stop-after 0a|0b|0c|0d で、条件・勝ち負けを数える前に止まる。--freeze-check <前の回の出力フォルダ> で、固定した保存から足が変わっていないかを確かめる。
固定の一覧は、取り込みのフォルダの全部のファイル(.none も)を名前の順に「<ファイル名> <sha256>」で 1 行ずつ、最後の行にも改行を付けたもの。
形 (A) は 2026-12-28 に計算済み(もう一度計算しない)。残りの (D) → (C) → (B) は、その形に要る通貨の固定が済んでから 1 回だけ。
出力の calib.csv は個人の約定の記録(勝ち負け)を含むので、公開の場所に置かない。
出力(--out の中): result.json(数字の全部)・rows.csv(脚・日ごと)・excluded.csv(外れた脚・日)・calib.csv(校正の行ごと)・freeze_<SYMBOL>.txt(固定したファイルの一覧と sha256)。
"""
import sys, os, re, csv, gzip, glob, json, math, bisect, random, hashlib, calendar, argparse, collections, statistics, datetime as dt
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
sys.dont_write_bytecode = True

# ================================================================ 定数(文面のとおり。値を見てから変えない)
D0, D1 = dt.date(2025, 12, 29), dt.date(2026, 12, 18)      # 期間 = 建ての足の UTC の日付(両端を含む)
Z90 = 1.645                                                # 90% の幅 = 値 ± 1.645 × 標準誤差
CAP = {"USDJPY": 9, "EURJPY": 18, "GBPJPY": 33, "AUDJPY": 18, "AUDCHF": 18}      # 幅の門の上限(刻みの数。円の組 0.001、AUDCHF 0.00001)
# (脚, 通貨, 建ての UTC の時刻 = JST の日付の前日, 長さ 分, 冬だけか)。並びは文面の順(同じ時刻の本が並ぶ時の順にも使う)
A_LEGS = (("EJ02", "EURJPY", (17, 0), 240, False), ("EJ04", "EURJPY", (19, 0), 120, False), ("UJ05", "USDJPY", (20, 0), 60, False),
          ("UJ0430", "USDJPY", (19, 30), 60, False), ("UJ0445", "USDJPY", (19, 45), 60, False),
          ("UJ0515", "USDJPY", (20, 15), 60, True), ("UJ0545", "USDJPY", (20, 45), 60, True))
B_LEGS = (("UJ02", "USDJPY", (17, 0), 240, False), ("AJ02", "AUDJPY", (17, 0), 240, False), ("UJ04", "USDJPY", (19, 0), 120, False),
          ("GJ04", "GBPJPY", (19, 0), 120, False), ("UJ0415", "USDJPY", (19, 15), 60, False))
# (脚, 通貨, 向き, 金利の差の引かれる側, 引く側)
C_LEGS = (("ROLL4H", "USDJPY", "PUT", "USD", "JPY"), ("ROLL4H_GJ", "GBPJPY", "PUT", "GBP", "JPY"), ("ROLL4H_AJ", "AUDJPY", "PUT", "AUD", "JPY"),
          ("ROLL4H_EJ", "EURJPY", "PUT", "EUR", "JPY"), ("ROLL4H_EU", "EURUSD", "CALL", "USD", "EUR"), ("ROLL4H_UC", "USDCHF", "PUT", "USD", "CHF"),
          ("ROLL4H_GC", "GBPCHF", "PUT", "GBP", "CHF"))
D_PAIRS = ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY")
GSPC_SHA = "9decb7c5b4d391639ad373aba91b36321573df0f9f3ec59076bbc3369ca38229"
FORM_PAIRS = {"A": ("USDJPY", "EURJPY"), "B": ("USDJPY", "AUDJPY", "GBPJPY", "AUDCHF"),
              "C": ("USDJPY", "GBPJPY", "AUDJPY", "EURJPY", "EURUSD", "USDCHF", "GBPCHF"), "D": D_PAIRS}
FORM_L = {"A": Fraction(3, 100), "B": Fraction(3, 100), "C": Fraction(5, 100), "D": Fraction(5, 100)}        # 線 L
SWAP_LINE = {"A": Fraction(6, 100), "B": Fraction(6, 100), "C": Fraction(10, 100), "D": Fraction(10, 100)}   # 見込みより大きい食い違いの線(入れ替わり)
COND_LINE = Fraction(8, 100)                                                                                 # 同じく(条件の食い違い)
# 校正に使う脚の定刻(JST)・長さ・条件の有無((A)(B) の定義のとおり)
LEG_DEF = {"EJ02": ((2, 0), 240, True), "EJ04": ((4, 0), 120, True), "UJ05": ((5, 0), 60, True), "UJ0430": ((4, 30), 60, True), "UJ0445": ((4, 45), 60, True),
           "UJ0515": ((5, 15), 60, True), "UJ0545": ((5, 45), 60, True), "UJ02": ((2, 0), 240, True), "AJ02": ((2, 0), 240, True), "UJ04": ((4, 0), 120, True),
           "GJ04": ((4, 0), 120, True), "UJ0415": ((4, 15), 60, True), "ACM10": ((10, 0), 180, False)}
REG_TRADE_LAST_JST, REG_QUOTE_ROWS, REG_FIX_ROWS = dt.date(2026, 12, 28), 396, 19     # 登録の時点の記録の範囲(後から増えた行は別の表)
# 校正で読む足(通貨:最初の日:最後の日)。提示の記録にあるほかの通貨(frxEURUSD・frxUSDCHF など)は、その通貨の手順 0 がまだなので読まない
CALIB_DAYS = ("frxUSDJPY:2026-12-14:2026-12-24,frxEURJPY:2026-12-14:2026-12-24,frxGBPJPY:2026-12-14:2026-12-24,"
              "frxAUDJPY:2026-12-14:2026-12-24,frxAUDCHF:2026-12-21:2026-12-24")
# 暦の下書きの数(文面。検算の対象)
DRAFT = {"A": dict(calendar=1156, fx_bars=846, gate=585, gate_winter=424, gate_summer=161, nights_gate=146, nights_gate_summer=80, nights=204, nights_summer=136,
                   legs={"EJ02": (145, 63), "EJ04": (145, 44), "UJ05": (135, 65), "UJ0430": (146, 145), "UJ0445": (144, 142), "UJ0515": (66, 64), "UJ0545": (65, 62)},
                   summer_gate={"EJ02": 0, "EJ04": 0, "UJ05": 2, "UJ0430": 80, "UJ0445": 79, "UJ0515": 0, "UJ0545": 0}),
         "B": dict(gate=365, nights_gate=145, legs={"UJ02": (135, 65), "AJ02": (80, 65), "UJ04": (135, 48), "GJ04": (109, 44), "UJ0415": (146, 143)},
                   acm=dict(calendar=51, fx_bars=36, gate=36)),
         "C": dict(nights=51, nights_summer=34, nights_winter=17, fx_nights=36, fx_nights_gbpchf=34),
         "D": dict(days=71, fx_days=53)}
ONE_MIN = dt.timedelta(minutes=1)
WD = "月火水木金土日"

# ================================================================ 小さな道具
def nth_sunday(y, m, n):
    f = dt.date(y, m, 1); return f + dt.timedelta(days=(6 - f.weekday()) % 7 + 7 * (n - 1))
def us_dst(d): return nth_sunday(d.year, 3, 2) <= d < nth_sunday(d.year, 11, 1)          # 米国の夏時間(3 月の第 2 日曜〜11 月の第 1 日曜の前日)
def season_of(d): return "summer" if us_dst(d) else "winter"
def digits(pair): return 3 if pair.endswith("JPY") else 5                                # 値の小数の桁(1 pip = 10 刻み)
def scale(pair): return 10 ** digits(pair)
def to_ticks(x, sc): return int((Decimal(str(x)) * sc).quantize(Decimal(1), rounding=ROUND_HALF_UP))    # 刻みの整数(四捨五入)
def epoch(t): return calendar.timegm(t.timetuple())
def fx_key(t): return t.strftime("%m/%d/%Y %H:%M")
def daterange(a, b):
    while a <= b: yield a; a += dt.timedelta(days=1)
def rank_point(sorted_vals, pct):
    """小さい順に並べ、割合 × 本数を切り上げた番目の値(pct は % の整数)。"""
    n = len(sorted_vals); return sorted_vals[max(1, -(-pct * n // 100)) - 1] if n else None
def rnd(x, nd=4): return None if x is None else round(float(x), nd)
def hm(mins): return "%02d:%02d" % (mins // 60, mins % 60)
def short_dates(ds):
    """日付の並びを「2026-05-05〜05-08(4)」のように短く書く(暦で続く日だけまとめる)。"""
    ds = sorted(set(ds)); out = []; i = 0
    while i < len(ds):
        j = i
        while j + 1 < len(ds) and (ds[j + 1] - ds[j]).days == 1: j += 1
        out.append(ds[i].isoformat() if i == j else "%s〜%s(%d)" % (ds[i], ds[j].isoformat()[5:], j - i + 1)); i = j + 1
    return " ".join(out)
def list_text(files, newline=True):
    """固定の一覧: 「<ファイル名> <そのファイルの sha256>」の行を名前の順に並べたもの。"""
    t = "\n".join("%s %s" % x for x in sorted(files)); return t + ("\n" if newline and files else "")
def sha_text(t): return hashlib.sha256(t.encode("utf-8")).hexdigest()

# ================================================================ FXCM の 1 分足
class FxBar:
    """1 本の始値。bs・as_ = 元の文字、bi・ai = 刻みの整数、mid = 中値(倍精度の小数のまま)、S = 買値と売値の整数の和、width = 幅(整数の差)。"""
    __slots__ = ("bs", "as_", "bi", "ai", "mid", "S", "width")
    def __init__(self, bs, as_, sc):
        self.bs, self.as_ = bs, as_; self.bi, self.ai = to_ticks(bs, sc), to_ticks(as_, sc)
        self.mid = (float(bs) + float(as_)) / 2; self.S = self.bi + self.ai; self.width = self.ai - self.bi
class Fxcm:
    """時刻の欄の先頭 16 文字で引く。同じ時刻が重なる時は、値が全部同じなら 1 本、違えばその時刻は「足なし」。前後の足では代えない。"""
    def __init__(self, dirs, pair, lo, hi):
        self.pair, self.sc, self.raw, self._bars = pair, scale(pair), {}, {}
        I = self.info = collections.OrderedDict(files=0, rows_read=0, dup_same=0, dup_diff=0, seconds_not_00=0, skipped_rows=0, unreadable_files=[])
        conflict = set(); a, b = lo.strftime("%Y%m%d"), hi.strftime("%Y%m%d"); years = {str(y) for y in range(lo.year - 1, hi.year + 2)}
        for d in dirs:
            for fn in sorted(glob.glob(os.path.join(d, pair + "_*.csv.gz"))) if d else ():
                m = re.match(r"%s_(\d{4})_\d+\.csv\.gz$" % pair, os.path.basename(fn))
                if not m or m.group(1) not in years: continue
                I["files"] += 1
                try:
                    with gzip.open(fn, "rt", newline="") as f:
                        rd = csv.reader(f); next(rd, None)                                 # 見出しの行は読み飛ばす
                        for r in rd:
                            if len(r) < 6 or not r[0][:2].isdigit(): I["skipped_rows"] += 1; continue
                            k = r[0][:16]; ymd = k[6:10] + k[0:2] + k[3:5]
                            if ymd < a or ymd > b: continue
                            I["rows_read"] += 1; I["seconds_not_00"] += r[0][16:] not in ("", ":00", ":00.000")
                            v = ",".join(r[1:]); old = self.raw.get(k)
                            if old is None: self.raw[k] = v
                            elif old == v or [float(x) for x in old.split(",")] == [float(x) for x in v.split(",")]: I["dup_same"] += 1
                            else: I["dup_diff"] += 1; conflict.add(k)
                except Exception as e: I["unreadable_files"].append("%s: %s" % (os.path.basename(fn), type(e).__name__))
        for k in conflict: del self.raw[k]
        I["conflict_minutes"] = sorted(conflict)[:50]
        n = inv = 0; first = last = None; pa, pb = D0.strftime("%Y%m%d"), D1.strftime("%Y%m%d")
        for k, v in self.raw.items():                                                      # 期間内の足の数と、売値が買値より低い足の数
            s = k[6:10] + k[0:2] + k[3:5]
            if pa <= s <= pb:
                p = v.split(","); n += 1; inv += float(p[4]) < float(p[0]); x = s + k[10:]
                first = x if first is None or x < first else first; last = x if last is None or x > last else last
        I["bars_in_period"], I["ask_below_bid_in_period"], I["first_in_period"], I["last_in_period"] = n, inv, first, last
    def get(self, t):
        k = fx_key(t)
        if k not in self._bars:
            v = self.raw.get(k); p = v.split(",") if v is not None else None
            self._bars[k] = FxBar(p[0], p[4], self.sc) if p else None                       # 欄 1 = 買値の始値、欄 5 = 売値の始値
        return self._bars[k]

# ================================================================ Deriv の 1 分足
class Deriv:
    """日ごとのファイルを読む。epoch が 60 で割り切れない足・ファイルの日付の外の足は捨てる(数える)。同じ時刻の重なりは FXCM と同じ扱い。
    値は刻みの整数(円の組は小数 3 桁、ほかは 5 桁に丸めた数)の (始値, 高値, 安値, 終値)。"""
    def __init__(self, root, sym, lo=None, hi=None):
        self.sym, self.sc, self.bars, self.days, self.files, self.none_files = sym, scale(sym[3:]), {}, collections.OrderedDict(), [], []
        folder = os.path.join(root, sym)
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
            m = re.match(r"(\d{4}-\d{2}-\d{2})\.json\.gz(\.none)?$", name)
            if not m: continue
            d = dt.date.fromisoformat(m.group(1))
            if (lo and d < lo) or (hi and d > hi): continue
            with open(os.path.join(folder, name), "rb") as f: blob = f.read()
            h = hashlib.sha256(blob).hexdigest()
            if m.group(2): self.none_files.append((name, h)); self.days[d] = dict(state="none", note=blob[:80].decode("utf-8", "replace"))
            else: self.files.append((name, h)); self.days[d] = self._read(d, blob)
    def _read(self, d, blob):
        st = dict(state="file", raw=0, not_div_60=0, outside_day=0, dup_same=0, dup_diff=0, finer_than_tick=0, flat=[0] * 24, holes=[])
        day0 = epoch(dt.datetime(d.year, d.month, d.day)); seen = {}; conflict = set()
        for c in json.loads(gzip.decompress(blob).decode("utf-8"), parse_float=Decimal):
            st["raw"] += 1; e = int(c["epoch"])
            if e % 60: st["not_div_60"] += 1; continue
            if not day0 <= e < day0 + 86400: st["outside_day"] += 1; continue
            v = tuple(Decimal(str(c[k])) for k in ("open", "high", "low", "close"))
            if e not in seen: seen[e] = v
            elif seen[e] == v: st["dup_same"] += 1
            else: st["dup_diff"] += 1; conflict.add(e)
        for e in conflict: del seen[e]
        for e, v in seen.items():
            t = tuple(to_ticks(x, self.sc) for x in v); st["finer_than_tick"] += sum(x * self.sc != y for x, y in zip(v, t))
            self.bars[e] = t; st["flat"][(e - day0) // 3600] += t[1] == t[2]                 # 動かない足 = 高値と安値が同じ
        es = sorted(seen); st["kept"] = len(es); st["first"], st["last"] = ((es[0] - day0) // 60, (es[-1] - day0) // 60) if es else (None, None)
        st["holes"] = [((p - day0) // 60 + 1, (q - day0) // 60 - 1) for p, q in zip(es, es[1:]) if q - p > 60]
        return st
    def at(self, t): return self.bars.get(epoch(t))

# ================================================================ 手順 0a: 取り込みの点検と固定
def step0a(dv):
    fd = [d for d, s in dv.days.items() if s["state"] == "file"]; tot = lambda k: sum(dv.days[d][k] for d in fd); r = collections.OrderedDict()
    r["files_json_gz"], r["files_none"], r["candles_total"], r["candles_raw_total"] = len(dv.files), len(dv.none_files), tot("kept"), tot("raw")
    r["first_day"], r["last_day"] = (min(fd).isoformat(), max(fd).isoformat()) if fd else (None, None)
    r["files_all"] = len(dv.files) + len(dv.none_files); r["sha256_of_list"] = sha_text(list_text(dv.files + dv.none_files))      # .none(サーバーが何も返さなかった日)も入れる
    ip = [x for x in dv.files if D0.isoformat() <= x[0][:10] <= D1.isoformat()]
    r["sha256_of_list_other_readings"] = collections.OrderedDict([("最後の改行なし", sha_text(list_text(dv.files + dv.none_files, False))), ("足のあるファイルだけ(.none を入れない)", sha_text(list_text(dv.files))),
        ("足のあるファイルだけ・最後の改行なし", sha_text(list_text(dv.files, False))), ("測りの期間の日だけ", sha_text(list_text(ip)))])
    r["in_period"] = dict(files_json_gz=len(ip), candles=sum(dv.days[d]["kept"] for d in fd if D0 <= d <= D1))
    r["discarded"] = dict(epoch_not_div_60=tot("not_div_60"), outside_file_day=tot("outside_day"), overlap_same=tot("dup_same"), overlap_diff=tot("dup_diff"))
    r["values_finer_than_tick"] = tot("finer_than_tick")
    dist = collections.Counter((d.weekday(), dv.days[d]["kept"]) for d in fd)
    r["candles_per_day"] = collections.OrderedDict(("%s %d 本" % (WD[w], n), c) for (w, n), c in sorted(dist.items(), key=lambda x: (x[0][0], -x[1])))
    r["days_off_guide"] = [dict(day=d.isoformat(), wd=WD[d.weekday()], candles=dv.days[d]["kept"], first=hm(dv.days[d]["first"]) if dv.days[d]["kept"] else None, last=hm(dv.days[d]["last"]) if dv.days[d]["kept"] else None)
                           for d in fd if dv.days[d]["kept"] != (1256 if d.weekday() == 4 else 1440)]                        # 目安: 月〜木 1,440 本、金 1,256 本
    r["days_not_starting_0000"] = [d.isoformat() for d in fd if dv.days[d]["first"] != 0]
    r["days_with_holes"] = [dict(day=d.isoformat(), wd=WD[d.weekday()], missing_minutes=sum(b - a + 1 for a, b in dv.days[d]["holes"]), spans=["%s〜%s" % (hm(a), hm(b)) if a != b else hm(a) for a, b in dv.days[d]["holes"]]) for d in fd if dv.days[d]["holes"]]
    miss = []
    for d in daterange(D0, max(D1, max(fd) if fd else D1)):
        if d.weekday() < 5 and (d not in dv.days or dv.days[d]["state"] == "none" or not dv.days[d]["kept"]):
            miss.append(dict(day=d.isoformat(), wd=WD[d.weekday()], in_period=d <= D1, why="サーバーが何も返さなかった(.none)" if d in dv.days else "ファイルなし"))
    r["weekdays_without_candles"] = miss; r["weekdays_without_candles_by_weekday"] = dict(collections.Counter(x["wd"] for x in miss))
    r["none_files"] = [n[:10] for n, _ in sorted(dv.none_files)]
    r["flat_candles_by_utc_hour"] = [sum(dv.days[d]["flat"][h] for d in fd) for h in range(24)]
    n = [0] * 24
    for e in dv.bars: n[e % 86400 // 3600] += 1
    r["candles_by_utc_hour"] = n; r["flat_candles_total"] = sum(r["flat_candles_by_utc_hour"]); return r

# ================================================================ 手順 0b: 時刻合わせの門
NAMES_0B = ("終値(t−2分)", "終値(t−1分)", "始値(t)", "終値(t)", "始値(t+1分)")
def step0b(fx, dv):
    """08:00・10:00・18:07 UTC の 3 つの分。|Deriv の 5 つの値 − FXCM の中値(丸めない)| を 1/20 pip の整数で持ち、夏冬ごとの中央値を分数のまま比べる。"""
    acc = {s: [[] for _ in NAMES_0B] for s in ("summer", "winter")}; miss = collections.Counter()
    for d in daterange(D0, D1):
        if d.weekday() >= 5: continue
        for h, m in ((8, 0), (10, 0), (18, 7)):
            t = dt.datetime(d.year, d.month, d.day, h, m); f = fx.get(t); c = [dv.at(t + k * ONE_MIN) for k in (-2, -1, 0, 1)]
            miss["weekday_minutes"] += 1; miss["fxcm_missing"] += f is None; miss["deriv_4_candles_missing"] += None in c
            if f is None or None in c: continue
            for i, v in enumerate((c[0][3], c[1][3], c[2][0], c[2][3], c[3][0])): acc[season_of(d)][i].append(abs(2 * v - f.S))
    out = collections.OrderedDict(counts=dict(miss)); ok = True
    for s in ("summer", "winter"):
        n = len(acc[s][0]); o = out[s] = collections.OrderedDict(n=n, looked=n >= 30)
        if not n: continue
        md = [Fraction(statistics.median(sorted(Fraction(x) for x in v))) / 20 for v in acc[s]]; lo = [rank_point(sorted(v), 50) for v in acc[s]]
        o["median_abs_diff_pip"] = collections.OrderedDict(zip(NAMES_0B, (rnd(x) for x in md)))
        if n >= 30:
            o["pass"] = min(md[1], md[2]) <= min(md); ok &= o["pass"]
            o["pass_if_median_is_ceil_rank"] = min(lo[1], lo[2]) <= min(lo)
    out["ok"] = ok; return out

# ================================================================ 脚・日の一覧(暦だけ)
def unit(form, group, leg, pair, night, season, t, dur, ct, kind, order, **kw):
    """kind: night = 直前 4 時間の条件と幅の門あり / acm = 門だけ / roll = どちらも無し / fix16 = 信号(00:30 → 00:55 の上げ、株高)。"""
    back = {"night": 240, "fix16": 25}.get(kind)
    return dict(form=form, group=group, leg=leg, pair=pair, sym="frx" + pair, night=night, season=season, t=t, tx=t + dt.timedelta(minutes=dur), dur=dur, ct=ct, kind=kind, order=order,
                tr=t - dt.timedelta(minutes=back) if back else None, cap=CAP[pair] if kind in ("night", "acm") else None, uid=(form, leg, night), **kw)
def gen_night(form, legs):
    out = []
    for d in daterange(D0, D1):                                       # d = 建ての足の UTC の日付。夜 = JST の日付 = 翌日(火〜金)
        j = d + dt.timedelta(days=1)
        if j.weekday() not in (1, 2, 3, 4): continue
        for i, (leg, pair, (h, m), dur, winter_only) in enumerate(legs):
            if winter_only and us_dst(d): continue                    # JST の日付の前日が夏なら建てない
            out.append(unit(form, form + "night", leg, pair, j, season_of(d), dt.datetime(d.year, d.month, d.day, h, m), dur, "CALL", "night", i))
    return out
def gen_acm():
    return [unit("B", "ACM10", "ACM10", "AUDCHF", d, season_of(d), dt.datetime(d.year, d.month, d.day, 1, 0), 180, "CALL", "acm", 0) for d in daterange(D0, D1) if d.weekday() == 0]
def load_rates(cal):
    with open(os.path.join(cal, "policy_rates.json"), encoding="utf-8") as f: R = json.load(f)
    with open(os.path.join(cal, "policy_rates_chf_nzd_cad.json"), encoding="utf-8") as f: R["CHF"] = json.load(f)["CHF"]
    return {c: sorted((str(a), float(b)) for a, b in v) for c, v in R.items()}
def rate_on(R, c, d, strict=False):
    v = None
    for a, b in R[c]:
        if (a < d.isoformat()) if strict else (a <= d.isoformat()): v = b      # 表の日付 ≤ NY の日付 の最後の値(strict は参考の読み方)
    return v
def gen_roll(R):
    from zoneinfo import ZoneInfo
    NY = ZoneInfo("America/New_York"); out = []; info = collections.OrderedDict()
    for d in daterange(D0 - dt.timedelta(days=1), D1):                 # d = NY の日付(水曜)
        if d.weekday() != 2: continue
        t = dt.datetime(d.year, d.month, d.day, 17, 0, tzinfo=NY).astimezone(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(minutes=70)
        if not D0 <= t.date() <= D1: continue
        for i, (leg, pair, ct, hi, lo) in enumerate(C_LEGS):
            gap = round(rate_on(R, hi, d) - rate_on(R, lo, d), 3); gap2 = round(rate_on(R, hi, d, True) - rate_on(R, lo, d, True), 3); ing = gap >= 2.0
            o = info.setdefault(leg, dict(pair=pair, nights=0, in_gate=0, in_gate_if_table_date_lt=0, gap_min=gap, gap_max=gap))
            o["nights"] += 1; o["in_gate"] += ing; o["in_gate_if_table_date_lt"] += gap2 >= 2.0; o["gap_min"] = min(o["gap_min"], gap); o["gap_max"] = max(o["gap_max"], gap)
            out.append(unit("C", "Cin" if ing else "Cout", leg, pair, d, season_of(d), t, 240, ct, "roll", i, rate_gap=gap))
    return out, info
def text_holidays(y):
    """Q223 の文面の銀行休業日(本番 is_bizday の書き起こし)。"""
    H = {dt.date(y, m, d) for m, d in ((1, 1), (2, 11), (4, 29), (5, 3), (5, 4), (5, 5), (8, 11), (11, 3), (11, 23))}
    if y >= 2020: H.add(dt.date(y, 2, 23))
    if y <= 2018: H.add(dt.date(y, 12, 23))
    e = 0.242194 * (y - 1980) - (y - 1980) // 4
    H.add(dt.date(y, 3, int(20.8431 + e))); aut = dt.date(y, 9, int(23.2488 + e)); H.add(aut)
    def nm(m, n): return [dt.date(y, m, d) for d in range(1, calendar.monthrange(y, m)[1] + 1) if dt.date(y, m, d).weekday() == 0][n - 1]
    H |= {nm(1, 2), nm(7, 3), nm(9, 3), nm(10, 2)}
    if y == 2019: H |= {dt.date(2019, 4, 30), dt.date(2019, 5, 1), dt.date(2019, 5, 2), dt.date(2019, 10, 22)}
    if y == 2020: H -= {nm(7, 3), nm(10, 2), dt.date(2020, 8, 11)}; H |= {dt.date(2020, 7, 23), dt.date(2020, 7, 24), dt.date(2020, 8, 10)}
    if y == 2021: H -= {nm(7, 3), nm(10, 2), dt.date(2021, 8, 11)}; H |= {dt.date(2021, 7, 22), dt.date(2021, 7, 23), dt.date(2021, 8, 8), dt.date(2021, 8, 9)}
    for h in sorted(H):
        if h.weekday() == 6:
            d = h + dt.timedelta(days=1)
            while d in H: d += dt.timedelta(days=1)
            H.add(d)
    if (aut - nm(9, 3)).days == 2: H.add(nm(9, 3) + dt.timedelta(days=1))
    return H | {dt.date(y, 1, 2), dt.date(y, 1, 3), dt.date(y, 12, 31)}
def text_gotobi(y0, y1):
    hol = {y: text_holidays(y) for y in range(y0 - 1, y1 + 1)}; out = set()
    for y in range(y0, y1 + 1):
        for m in range(1, 13):
            for dd in (5, 10, 15, 20, 25, calendar.monthrange(y, m)[1]):
                d = dt.date(y, m, dd)
                while d.weekday() >= 5 or d in hol[d.year]: d -= dt.timedelta(days=1)
                out.add(d)
    return out
def gen_fix16(cal, ops):
    info = collections.OrderedDict(); G = text_gotobi(D0.year, D1.year + 1); days = [d for d in daterange(D0, D1) if d in G]
    if ops:                                                            # 食い違う時は本番(is_gotobi)を正とする(Q223 の文面)
        sys.path.insert(0, ops); import to_live as L
        prod = [d for d in daterange(D0, D1) if L.is_gotobi(d)]; info["mismatch_with_production"] = sorted(str(d) for d in set(prod) ^ set(days)); days = prod
    else: info["mismatch_with_production"] = "本番と突き合わせていない(--ops なし。文面の書き起こしで数えた)"
    with open(os.path.join(cal, "gspc_daily.json"), "rb") as f: raw = f.read()
    info["gspc_sha256"] = hashlib.sha256(raw).hexdigest(); info["gspc_sha256_ok"] = info["gspc_sha256"] == GSPC_SHA
    res = json.loads(raw)["chart"]["result"][0]
    spx = [(dt.datetime.fromtimestamp(ts, dt.timezone.utc).date(), c) for ts, c in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]) if c is not None]; sd = [d for d, _ in spx]
    out = []
    for d in days:
        i = bisect.bisect_left(sd, d) - 1                              # ref = D より前の日付の最後の取引日、prev = その 1 つ前
        up = spx[i][1] > spx[i - 1][1]; stale = (d - sd[i]).days > 5     # 5 日を超える日は 4 通貨とも数える(Q223 の文面)
        for k, pair in enumerate(D_PAIRS): out.append(unit("D", "D4", pair, pair, d, season_of(d), dt.datetime(d.year, d.month, d.day, 0, 55), 16, "PUT", "fix16", k, spx_up=up, stale=stale))
    info["gotobi_days"], info["spx_up_days"], info["stale_days"] = len(days), len({u["night"] for u in out if u["spx_up"]}), len({u["night"] for u in out if u["stale"]})
    return out, info

# ================================================================ 足の有無と幅の門(条件・勝ち負けは見ない)
def availability(u, FX, DV):
    fx, dv = FX[u["pair"]], DV[u["sym"]]; when = [("entry", u["t"]), ("exit", u["tx"])] + ([("ref", u["tr"])] if u["tr"] else [])
    u["fb"], u["db"] = {k: fx.get(t) for k, t in when}, {k: dv.at(t) for k, t in when}
    u["fx_bars"], u["dv_bars"] = int(None not in u["fb"].values()), int(None not in u["db"].values())
    over = [k for k, b in u["fb"].items() if u["cap"] is not None and b is not None and b.width > u["cap"]]
    u["fx_gate"] = int(bool(u["fx_bars"]) and not over); u["gate_over"] = "+".join(k for k in ("ref", "entry", "exit") if k in over) if u["fx_bars"] else ""
    u["fx_inverted"] = int(any(b is not None and b.width < 0 for b in u["fb"].values()))
    u["eligible"] = int(u["fx_gate"] and u["dv_bars"])                  # 対象の脚・日(fx_gate は fx_bars を含む)
    u["reason"] = "" if u["eligible"] else "FXCM の足なし" if not u["fx_bars"] else "幅の門" if not u["fx_gate"] else "Deriv の足なし"
def ladder(us):
    n = lambda k: sum(u[k] for u in us); nights = lambda k: len({u["night"] for u in us if u[k]})
    return collections.OrderedDict(calendar=len(us), fx_bars=n("fx_bars"), gate=n("fx_gate"), eligible=n("eligible"), nights_calendar=len({u["night"] for u in us}),
                                   nights_fx_bars=nights("fx_bars"), nights_gate=nights("fx_gate"), nights_eligible=nights("eligible"), deriv_bars_any=n("dv_bars"))

# ================================================================ 条件と勝ち負け
def outcomes(u, FX, DV):
    """主 = FXCM の研究どおりの数え方 と Deriv の置き換え(始値)。別の形 (s1)(s2) と並べるだけの FXCM の数え方もここで出す。同値は条件不成立・負け。"""
    kind, put, nd = u["kind"], u["ct"] == "PUT", digits(u["pair"]); fb, db, fx, dv = u["fb"], u["db"], FX[u["pair"]], DV[u["sym"]]; t, tx, tr = u["t"], u["tx"], u["tr"]
    def win(e, x): return int(x < e) if put else int(x > e)
    def cond(e, r):
        if kind == "night": return int(e < r)                                             # 直前 4 時間に下げた
        if kind == "fix16": return int(e > r or u["spx_up"] or u["stale"])                # 信号 (1) 直前の上げ、または (2) 株高
        return 1
    for k in ("fx_ref", "fx_entry", "fx_exit", "fx_cond", "fx_win", "fx_strict_win", "fx_unr_cond", "fx_unr_win", "fx_sig1", "dv_ref", "dv_entry", "dv_exit", "dv_cond", "dv_win", "dv_sig1",
              "s1_ref", "s1_entry", "s1_exit", "s1_cond", "s1_win", "s2_ref", "s2_entry", "s2_exit", "s2_cond", "s2_win", "s2_fx_cond", "s2_fx_win"): u[k] = None
    # ---- FXCM: (A)(B)(C) は round(中値, 桁) どうし、(D) は整数の和 S どうし
    if u["fx_bars"]:
        val = (lambda b: b.S) if kind == "fix16" else (lambda b: round(b.mid, nd))
        e, x, r = val(fb["entry"]), val(fb["exit"]), val(fb["ref"]) if tr else None
        u["fx_entry"], u["fx_exit"], u["fx_ref"], u["fx_cond"], u["fx_win"] = e, x, r, cond(e, r), win(e, x)
        if kind == "fix16": u["fx_sig1"] = int(e > r)
        # 厳しい側: 上は 建て 売値・判定 買値、下は 建て 買値・判定 売値 / 丸めない比べ: 整数の和どうし(条件も)
        u["fx_strict_win"] = win(fb["entry"].bi, fb["exit"].ai) if put else win(fb["entry"].ai, fb["exit"].bi)
        u["fx_unr_cond"], u["fx_unr_win"] = cond(fb["entry"].S, fb["ref"].S if tr else None), win(fb["entry"].S, fb["exit"].S)
    # ---- Deriv の置き換え(主): 建て値 = 始値(t)、判定値 = 始値(t + 長さ)、条件 = 始値(t) と 始値(t − 240 分)((D) は 00:55 と 00:30)
    if u["dv_bars"]:
        e, x, r = db["entry"][0], db["exit"][0], db["ref"][0] if tr else None
        u["dv_entry"], u["dv_exit"], u["dv_ref"], u["dv_cond"], u["dv_win"] = e, x, r, cond(e, r), win(e, x)
        if kind == "fix16": u["dv_sig1"] = int(e > r)
    # ---- (s1) 直前の終値どうし: 終値(t − 1 分)・終値(t + 長さ − 1 分)・条件は 終値(t − 1 分) と 終値(t − 241 分)
    c = [dv.at(t - ONE_MIN), dv.at(tx - ONE_MIN)] + ([dv.at(tr - ONE_MIN)] if tr else []); u["s1_bars"] = int(None not in c)
    if u["s1_bars"]:
        e, x, r = c[0][3], c[1][3], c[2][3] if tr else None; u["s1_entry"], u["s1_exit"], u["s1_ref"], u["s1_cond"], u["s1_win"] = e, x, r, cond(e, r), win(e, x)
    # ---- (s2) 1 分遅れ: 始値(t + 1 分)・始値(t + 長さ + 1 分)・条件は 始値(t + 1 分) と 始値(t − 240 分)。(D) は信号を定刻のままにし、FXCM も S(01:12) < S(00:56) で数える
    c = [dv.at(t + ONE_MIN), dv.at(tx + ONE_MIN)] + ([db["ref"]] if tr else []) + ([db["entry"]] if kind == "fix16" else []); u["s2_bars"] = int(None not in c)
    if u["s2_bars"]:
        e, x, r = c[0][0], c[1][0], c[2][0] if tr else None
        u["s2_entry"], u["s2_exit"], u["s2_ref"], u["s2_cond"], u["s2_win"] = e, x, r, cond(db["entry"][0] if kind == "fix16" else e, r), win(e, x)
    u["s2_fx_bars"], u["s2_fx_cond"], u["s2_fx_win"] = u["fx_bars"], u["fx_cond"], u["fx_win"]
    if kind == "fix16":
        a, b = fx.get(t + ONE_MIN), fx.get(tx + ONE_MIN); u["s2_fx_bars"] = int(bool(u["fx_bars"]) and a is not None and b is not None); u["s2_fx_win"] = win(a.S, b.S) if u["s2_fx_bars"] else None
    # ---- 集合: 別の形に要る足が無い脚・日は、その形からだけ外す。幅の門なしは足が 3 本あれば数える
    u["elig_s1"], u["elig_s2"] = int(u["eligible"] and u["s1_bars"]), int(u["eligible"] and u["s2_bars"] and u["s2_fx_bars"])
    u["elig_s1_own"], u["elig_s2_own"] = int(u["fx_gate"] and u["s1_bars"]), int(u["fx_gate"] and u["s2_bars"] and u["s2_fx_bars"])   # 別の読み: その形の足だけで集合を決める
    u["elig_nogate"] = int(u["fx_bars"] and u["dv_bars"])
    def cell(ok, f, d): return "" if not ok else {(1, 1): "both", (1, 0): "fx_only", (0, 1): "dv_only", (0, 0): "none"}[f, d]
    u["cell"], u["s1_cell"], u["s2_cell"] = cell(u["eligible"], u["fx_cond"], u["dv_cond"]), cell(u["elig_s1"], u["fx_cond"], u["s1_cond"]), cell(u["elig_s2"], u["s2_fx_cond"], u["s2_cond"])
    if u["dv_bars"] and not u["fx_gate"] and u["dv_cond"]: u["cell"] = "uncounted_by_research"      # 研究が数えていない本(FXCM の足が無いか幅の門で外れた)

# 数え方 = (名前, 集合, FXCM の条件, FXCM の勝ち, Deriv の条件, Deriv の勝ち, 当てる形)
Way = collections.namedtuple("Way", "name elig fc fw dc dw forms")
MAIN = Way("主", "eligible", "fx_cond", "fx_win", "dv_cond", "dv_win", "ABCD")
S1 = Way("(s1) 直前の終値どうし", "elig_s1", "fx_cond", "fx_win", "s1_cond", "s1_win", "ABCD")
S2 = Way("(s2) 1 分遅れ", "elig_s2", "s2_fx_cond", "s2_fx_win", "s2_cond", "s2_win", "ABCD")
STRICT = Way("FXCM 厳しい側", "eligible", "fx_cond", "fx_strict_win", "dv_cond", "dv_win", "ABCD")
UNROUNDED = Way("FXCM 丸めない比べ", "eligible", "fx_unr_cond", "fx_unr_win", "dv_cond", "dv_win", "ABC")
NOGATE = Way("FXCM 幅の門なし", "elig_nogate", "fx_cond", "fx_win", "dv_cond", "dv_win", "AB")

# ================================================================ 量るもの(R・T と、夜を単位にした標準誤差)
def summarize(us, w=MAIN, flip=None):
    """flip = (uid, 置き換えた後の Deriv の勝ち): 1 本だけ置き換えて全部計算し直す(ぎりぎりの決まり)。"""
    c = collections.Counter(); per = collections.OrderedDict()
    for u in us:
        if not u[w.elig]: continue
        f, d, fw, dw = u[w.fc], u[w.dc], u[w.fw], u[w.dw]
        if flip is not None and u["uid"] == flip[0]: dw = flip[1]
        p = per.setdefault(u["night"], collections.Counter()); c["eligible"] += 1            # 夜の集合 = 対象の脚・日が 1 つ以上ある夜
        if f: c["NF"] += 1; c["WF"] += fw; p["nF"] += 1; p["wF"] += fw
        if d: c["ND"] += 1; c["WD"] += dw; p["nD"] += 1; p["wD"] += dw
        if f and d:
            c["both"] += 1; p["m"] += 1; p["d"] += dw - fw
            c["both_win" if fw and dw else "fx_only_win" if fw else "dv_only_win" if dw else "both_lose"] += 1
        else: c["fx_only" if f else "dv_only" if d else "neither"] += 1
    s = collections.OrderedDict(way=w.name); s.update(ladder(us)); s["eligible"] = c["eligible"]; del s["nights_eligible"]
    s["N"] = N = len(per); s["nights_both"] = sum(p["m"] > 0 for p in per.values())
    for k in ("NF", "WF", "ND", "WD", "both", "fx_only", "dv_only", "neither", "both_win", "fx_only_win", "dv_only_win", "both_lose"): s[k] = c[k]
    q = lambda a, b: Fraction(a, b) if b else None; m, NF, WF, ND, WD = c["both"], c["NF"], c["WF"], c["ND"], c["WD"]
    s["fx_winrate"], s["dv_winrate"] = q(WF, NF), q(WD, ND); s["both_fx_winrate"], s["both_dv_winrate"] = q(c["both_win"] + c["fx_only_win"], m), q(c["both_win"] + c["dv_only_win"], m)
    s["agree"], s["swap"] = q(c["both_win"] + c["both_lose"], m), q(c["fx_only_win"] + c["dv_only_win"], m)
    s["cond_disagree"] = q(c["fx_only"] + c["dv_only"], m + c["fx_only"] + c["dv_only"])
    R = s["R"] = q(c["dv_only_win"] - c["fx_only_win"], m); T = s["T"] = Fraction(WD, ND) - Fraction(WF, NF) if ND and NF else None
    s["R_se"] = s["T_se"] = None
    if N >= 2 and m:                                                   # √( N ÷(N − 1)× Σ(d_n − R × m_n)² )÷ Σm_n
        s["R_se"] = math.sqrt(Fraction(N, N - 1) * sum((p["d"] - R * p["m"]) ** 2 for p in per.values())) / m
    if N >= 2 and ND and NF:                                           # u_n =(wD_n −(WD ÷ ND)× nD_n)÷ ND −(wF_n −(WF ÷ NF)× nF_n)÷ NF
        s["T_se"] = math.sqrt(Fraction(N, N - 1) * sum(((p["wD"] - Fraction(WD, ND) * p["nD"]) / ND - (p["wF"] - Fraction(WF, NF) * p["nF"]) / NF) ** 2 for p in per.values()))
    for k in ("R", "T"):
        ok = s[k] is not None and s[k + "_se"] is not None
        s[k + "_lo"], s[k + "_hi"] = (float(s[k]) - Z90 * s[k + "_se"], float(s[k]) + Z90 * s[k + "_se"]) if ok else (None, None)
    s["_per"] = per; return s
def pub(s):
    """json に書ける形。R・T と幅は pt(% ポイント)で小数 6 桁まで。"""
    o = collections.OrderedDict()
    for k, v in s.items():
        if k.startswith("_") or k in ("R", "T", "R_se", "T_se", "R_lo", "R_hi", "T_lo", "T_hi"): continue
        o[k] = "%d/%d" % (v.numerator, v.denominator) if isinstance(v, Fraction) else v
        if isinstance(v, Fraction): o[k + "_pct"] = round(100 * float(v), 4)
    for k in ("R", "T"):
        o[k + "_pt"] = None if s[k] is None else round(100 * float(s[k]), 6); o[k + "_se_pt"] = None if s[k + "_se"] is None else round(100 * s[k + "_se"], 6)
        o[k + "_90_pt"] = None if s[k + "_lo"] is None else [round(100 * s[k + "_lo"], 6), round(100 * s[k + "_hi"], 6)]
    return o
def bootstrap(s, B, seed):
    """夜を重複ありで引き直した幅(並べるだけ。答えには使わない)。"""
    per = [(p["m"], p["d"], p["nD"], p["wD"], p["nF"], p["wF"]) for p in s["_per"].values()]; N = len(per)
    if N < 2 or B <= 0: return None
    rng = random.Random(seed); Rs, Ts = [], []
    for _ in range(B):
        m, d, nD, wD, nF, wF = map(sum, zip(*rng.choices(per, k=N)))
        if m: Rs.append(d / m)
        if nD and nF: Ts.append(wD / nD - wF / nF)
    rg = lambda v: [round(100 * rank_point(v, 5), 4), round(100 * rank_point(v, 95), 4)] if v else None
    return dict(draws=B, seed=seed, R_90_pt=rg(sorted(Rs)), T_90_pt=rg(sorted(Ts)), note="並べるだけ(5% 点と 95% 点)。答えは式の幅で決める")

# ================================================================ 答えの当てはめ
def classify(s, L, ks):
    """(一)〜(五) を順に当てはめ、最初に当たったもの。値は分数のまま線と比べる。ks = 使う量((C) は R だけ)。"""
    if s["both"] < 100 or s["nights_both"] < 30: return "一", "わからない(本数不足)"
    if any(s[k] is None or s[k + "_lo"] is None for k in ks): return "五", "わからない"
    if any(s[k] <= -L and s[k + "_hi"] < 0 for k in ks): return "二", "写っていない(下に)"
    if any(s[k] >= L and s[k + "_lo"] > 0 for k in ks): return "三", "写っていない(上に)"
    if all(-L / 2 <= s[k] < L and s[k + "_lo"] > -float(L) for k in ks): return "四", "写っている"
    return "五", "わからない"
def condition_table(s, L, ks):
    """(一)〜(四) それぞれの入力・線・当たり外れ(順番に関係なく、1 つずつの真偽)。"""
    o = collections.OrderedDict(line_L_pt=100 * float(L), uses=list(ks)); f = lambda k, g: None if s[k + "_lo"] is None else bool(g(s[k], s[k + "_lo"], s[k + "_hi"]))
    o["一"] = dict(text="両方が建てる本が 100 本に満たない、または両方が建てる本のある夜が 30 に満たない", both=s["both"], nights_both=s["nights_both"], hit=s["both"] < 100 or s["nights_both"] < 30)
    e = {k: dict(value_le_minus_L=f(k, lambda v, lo, hi: v <= -L), upper_end_below_0=f(k, lambda v, lo, hi: hi < 0)) for k in ks}
    o["二"] = dict(text="R か T のどちらかで、値が −L 以下、かつ 90% の幅の上の端が 0 より下", each=e, hit=any(all(x.values()) for x in e.values()))
    e = {k: dict(value_ge_L=f(k, lambda v, lo, hi: v >= L), lower_end_above_0=f(k, lambda v, lo, hi: lo > 0)) for k in ks}
    o["三"] = dict(text="どちらかで、値が +L 以上、かつ下の端が 0 より上", each=e, hit=any(all(x.values()) for x in e.values()))
    e = {k: dict(value_ge_minus_half_L=f(k, lambda v, lo, hi: v >= -L / 2), value_lt_L=f(k, lambda v, lo, hi: v < L), lower_end_above_minus_L=f(k, lambda v, lo, hi: lo > -float(L))) for k in ks}
    o["四"] = dict(text="R と T の両方で、値が −L÷2 以上 +L 未満、かつ下の端が −L より上", each=e, hit=all(all(x.values()) for x in e.values()))
    return o
def borderline(us, cls, L, ks):
    """ぎりぎり: (四) は両方勝ちのいちばん早い 1 本の Deriv を負けに、(二) は FXCM だけ勝ちのいちばん早い 1 本の Deriv を勝ちに、(三) は Deriv だけ勝ちのいちばん早い 1 本の Deriv を負けに。"""
    if cls not in ("二", "三", "四"): return None
    fw, dw, new = {"四": (1, 1, 0), "二": (1, 0, 1), "三": (0, 1, 0)}[cls]
    pool = [u for u in us if u["cell"] == "both" and u["fx_win"] == fw and u["dv_win"] == dw]
    if not pool: return dict(note="置き換える本が無い", changed=False)
    u = min(pool, key=lambda u: (u["t"], u["order"])); s = summarize(us, MAIN, (u["uid"], new)); c2, l2 = classify(s, L, ks)
    return dict(replaced=dict(leg=u["leg"], night=u["night"].isoformat(), t_utc=u["t"].strftime("%Y-%m-%d %H:%M"), deriv_win_from=dw, deriv_win_to=new), candidates=len(pool),
                after=pub(s), conditions_after=condition_table(s, L, ks), class_after=c2, label_after=l2, changed=c2 != cls)
def answer(form, us, ok0b, calib, B, seed):
    o = collections.OrderedDict(); L = FORM_L[form]; ks = ("R",) if form == "C" else ("R", "T"); notes = []
    if not ok0b:
        o["label_final"] = "時刻合わせ不成立"; o["notes"] = ["手順 0b で外れた通貨があるので、この形は答えを出さない(置き換えを直すなら新しい登録)"]; return o
    s = summarize(us); cls, lab = classify(s, L, ks); o["stats"], o["conditions"], o["class"], o["label_by_order"] = pub(s), condition_table(s, L, ks), cls, lab
    bl = o["borderline"] = borderline(us, cls, L, ks)
    if bl and bl["changed"]: lab = {"四": "わからない(ぎりぎり)", "二": "写っていない(下に・ぎりぎり)", "三": "写っていない(上に・ぎりぎり)"}[cls]
    o["label_after_borderline"] = lab
    if calib["bad"]:
        notes.append("置き換えが実物を再現していない疑い(校正の線に当たった項目: %s)" % "・".join(calib["bad_items"]))
        if lab == "写っている": lab = "わからない"; notes.append("校正が悪いので「写っている」は出さない")
        elif lab.startswith("写っていない"): notes.append("元の違いか置き換えの違いかは分けられていない")
    if calib["k5"]["px_fix_check"]["rows_neither"]: notes.append("始値・終値の読みは未確認(px_m60・px_fix がどちらとも違う行 %d)" % calib["k5"]["px_fix_check"]["rows_neither"])
    if lab.startswith("写っていない(上に"): notes.append("上にずれた時は良い知らせとして使わず、まず置き換えと時刻合わせを疑う")
    if form in ("C", "D") and lab == "写っている": notes.append("実物の契約での照合なし")
    big = [n for n, v, line in (("入れ替わりの割合", s["swap"], SWAP_LINE[form]), ("条件の食い違いの割合", s["cond_disagree"], COND_LINE)) if v is not None and v >= line]
    o["larger_than_expected"] = dict(swap_pct=rnd(100 * s["swap"]) if s["swap"] is not None else None, swap_line_pct=100 * float(SWAP_LINE[form]), cond_disagree_pct=rnd(100 * s["cond_disagree"]) if s["cond_disagree"] is not None else None,
                                     cond_line_pct=100 * float(COND_LINE), hit=bool(big), which=big)
    if big: notes.append("元の違いが見込みより大きい(%s)" % "・".join(big))
    o["label_final"], o["notes"] = lab, notes; o["bootstrap"] = bootstrap(s, B, seed); return o

# ================================================================ 並べる表
def splits(us):
    """全体・夏冬・脚ごと・脚 × 夏冬。"""
    J = {"summer": "夏", "winter": "冬"}; legs = list(dict.fromkeys(u["leg"] for u in us)); out = [("全体", us)] + [(J[s], [u for u in us if u["season"] == s]) for s in J]
    for g in legs: out.append((g, [u for u in us if u["leg"] == g])); out += [("%s %s" % (g, J[s]), [u for u in us if u["leg"] == g and u["season"] == s]) for s in J]
    return [(k, v) for k, v in out if v]
def dist20(v):
    """1/20 pip の整数の並びの、平均・中央値・標準偏差(n − 1)・5/25/75/95% 点・絶対値が 0.5 pip と 1 pip を超える割合(pip)。"""
    if not v: return dict(n=0)
    s = sorted(v); p = [x / 20 for x in v]; pick = lambda q: rank_point(s, q) / 20
    return collections.OrderedDict(n=len(v), mean=rnd(Fraction(sum(v), 20 * len(v))), median=rnd(statistics.median(p)), sd=rnd(statistics.stdev(p)) if len(v) > 1 else None, p5=pick(5), p25=pick(25), p75=pick(75), p95=pick(95),
                                   abs_gt_half_pip_pct=round(100 * sum(abs(x) > 10 for x in v) / len(v), 2), abs_gt_1pip_pct=round(100 * sum(abs(x) > 20 for x in v) / len(v), 2))
def value_table(us):
    """(5) 値の差。条件に関係なく、2 つの元に足のある脚・日ぜんぶ。FXCM は丸めない中値(S ÷ 2)。"""
    out = collections.OrderedDict()
    for name, g in (("幅の門を通る本", 1), ("幅の門で外れる本", 0)):
        x = [u for u in us if u["elig_nogate"] and u["fx_gate"] == g]; o = out[name] = collections.OrderedDict(n=len(x))
        if not x: continue
        for k, nm in (("entry", "建ての分"), ("exit", "判定の分"), ("ref", "4 時間前(条件)の分")):
            if x[0]["tr"] or k != "ref": o[nm] = dist20([2 * u["db"][k][0] - u["fb"][k].S for u in x])
        dvm, fxm = [2 * (u["db"]["exit"][0] - u["db"]["entry"][0]) for u in x], [u["fb"]["exit"].S - u["fb"]["entry"].S for u in x]; pick = lambda v: {k: dist20(v)[k] for k in ("mean", "median", "sd")}
        o["値幅の差(Deriv − FXCM)"], o["値幅 Deriv"], o["値幅 FXCM"] = pick([a - b for a, b in zip(dvm, fxm)]), pick(dvm), pick(fxm)
    return out
def tie_table(us):
    """(6) 同値の本数。勝ち負けの同値 = 判定が建てと同じ値、条件の同値 = 建てが 4 時間前と同じ値(FXCM は丸めた中値)。"""
    el = [u for u in us if u["eligible"]]; o = collections.OrderedDict()
    def four(x, a, b):
        f, d = [u["fx_" + a] == u["fx_" + b] for u in x], [u["dv_" + a] == u["dv_" + b] for u in x]
        return collections.OrderedDict(n=len(x), fxcm=sum(f), deriv=sum(d), both_sources=sum(p and q for p, q in zip(f, d)), fxcm_only=sum(p and not q for p, q in zip(f, d)), deriv_only=sum(q and not p for p, q in zip(f, d)))
    o["勝ち負け: 対象の脚・日"], o["勝ち負け: 両方が建てる本"] = four(el, "exit", "entry"), four([u for u in el if u["cell"] == "both"], "exit", "entry")
    o["FXCM の条件の本での FXCM の同値"], o["Deriv の条件の本での Deriv の同値"] = sum(u["fx_exit"] == u["fx_entry"] for u in el if u["fx_cond"]), sum(u["dv_exit"] == u["dv_entry"] for u in el if u["dv_cond"])
    if el and el[0]["tr"]: o["条件: 対象の脚・日"] = four(el, "entry", "ref")
    return o
def uncounted_table(us):
    """(8) 研究が数えていない本。割合の分母 = Deriv の足があって Deriv の条件が成り立つ本の全部(暦の脚・日の中)。"""
    out = collections.OrderedDict()
    for name, x in splits(us):
        dvc = [u for u in x if u["dv_bars"] and u["dv_cond"]]; un = [u for u in x if u["cell"] == "uncounted_by_research"]; g = [u for u in un if u["fx_bars"]]; gb = [u for u in g if u["fx_cond"]]
        pc = lambda a, b: round(100 * a / b, 2) if b else None; same = lambda v: sum(u["fx_win"] == u["dv_win"] for u in v)
        out[name] = collections.OrderedDict(calendar=len(x), deriv_enters=len(dvc), uncounted=len(un), share_pct=pc(len(un), len(dvc)), no_fxcm_bars=len(un) - len(g), gate=len(g), deriv_wins=sum(u["dv_win"] for u in un), deriv_winrate_pct=pc(sum(u["dv_win"] for u in un), len(un)),
            gate_and_fxcm_cond=len(gb), gate_and_fxcm_cond_same_result=same(gb), agree_with_fxcm_without_gate_pct=pc(same(gb), len(gb)), gate_all_same_result=same(g), agree_ignoring_fxcm_cond_pct=pc(same(g), len(g)))
    return out
def show(u, v, src):
    if v is None: return ""
    if src == "fx": return "%.4f" % (v / 2000) if u["kind"] == "fix16" else "%.*f" % (digits(u["pair"]), v)
    return "%.*f" % (digits(u["pair"]), v / scale(u["pair"]))
def disagreement_lists(us):
    """(10) 勝ち負けが入れ替わった本・条件が食い違った本の一覧。"""
    sw, cd = [], []
    for u in sorted((u for u in us if u["eligible"]), key=lambda u: (u["t"], u["order"])):
        r = collections.OrderedDict(night=u["night"].isoformat(), leg=u["leg"], season=u["season"], t_utc=u["t"].strftime("%Y-%m-%d %H:%M"), **{k: show(u, u[k], k[:2]) for k in ("fx_ref", "fx_entry", "fx_exit", "dv_ref", "dv_entry", "dv_exit")})
        r["fx_move_pip"], r["dv_move_pip"] = (u["fb"]["exit"].S - u["fb"]["entry"].S) / 20, (u["dv_exit"] - u["dv_entry"]) / 10
        if u["tr"]: r["fx_abs_entry_ref_pip"], r["fx_abs_entry_ref_unrounded_pip"], r["dv_abs_entry_ref_pip"] = abs_gap(u)
        if u["cell"] == "both" and u["fx_win"] != u["dv_win"]: sw.append(dict(r, kind="FXCM だけ勝ち" if u["fx_win"] else "Deriv だけ勝ち"))
        if u["cell"] in ("fx_only", "dv_only"): cd.append(dict(r, kind="FXCM だけ建てる" if u["fx_cond"] else "Deriv だけ建てる", fx_win=u["fx_win"], dv_win=u["dv_win"]))
    return sw, cd
def abs_gap(u):
    """|建て − 4 時間前|(pip)。FXCM の数え方の値(丸めた中値)・FXCM の丸めない中値・Deriv。"""
    e, r = (u["fb"][k] for k in ("entry", "ref")); rounded = abs(round(u["fx_entry"] * u["sc"]) - round(u["fx_ref"] * u["sc"])) / 10 if u["kind"] != "fix16" else abs(e.S - r.S) / 20
    return round(rounded, 2), abs(e.S - r.S) / 20, abs(u["dv_entry"] - u["dv_ref"]) / 10
def tables(form, us):
    T = collections.OrderedDict(); sp = splits(us); el = [u for u in us if u["eligible"]]; g = [u for u in us if u["fx_gate"]]
    T["(1)〜(3) 本数の段・勝率・R・T・4 通り"] = collections.OrderedDict((k, pub(summarize(x))) for k, x in sp)
    T["(4) 条件の食い違い"] = o = collections.OrderedDict()
    for k, x in sp:
        if not x[0]["tr"]: continue
        c = [abs_gap(u) for u in x if u["cell"] in ("fx_only", "dv_only")]; s = summarize(x)
        o[k] = collections.OrderedDict(n=len(c), fx_only=s["fx_only"], dv_only=s["dv_only"], pct=rnd(100 * s["cond_disagree"]) if s["cond_disagree"] is not None else None)
        for i, nm in enumerate(("fx_abs_entry_ref_pip", "fx_abs_entry_ref_unrounded_pip", "dv_abs_entry_ref_pip")): o[k][nm] = dict(median=rnd(statistics.median(v[i] for v in c), 2), max=max(v[i] for v in c)) if c else None
    T["(5) 値の差(pip)"] = collections.OrderedDict((k, value_table(x)) for k, x in sp)
    T["(6) 同値"] = collections.OrderedDict((k, tie_table(x)) for k, x in sp)
    T["(7) 別の形・並べるだけの数え方"] = v = collections.OrderedDict((w.name, collections.OrderedDict((k, pub(summarize(x, w))) for k, x in sp)) for w in (S1, S2, STRICT, UNROUNDED, NOGATE) if form in w.forms)
    e1, e2 = [u for u in us if u["elig_s1"]], [u for u in us if u["elig_s2"]]; n = lambda x, a, b: sum(u[a] != u[b] for u in x)
    T["(7) 主との違い"] = collections.OrderedDict([
        ("(s1)", dict(units=len(e1), deriv_win_differs=n(e1, "dv_win", "s1_win"), deriv_cond_differs=n(e1, "dv_cond", "s1_cond"), deriv_win_differs_in_main_both=n([u for u in e1 if u["cell"] == "both"], "dv_win", "s1_win"),
                      units_if_own_bars_only=sum(u["elig_s1_own"] for u in us))),
        ("(s2)", dict(units=len(e2), deriv_win_differs=n(e2, "dv_win", "s2_win"), deriv_cond_differs=n(e2, "dv_cond", "s2_cond"), deriv_win_differs_in_main_both=n([u for u in e2 if u["cell"] == "both"], "dv_win", "s2_win"),
                      units_if_own_bars_only=sum(u["elig_s2_own"] for u in us))),
        ("FXCM 丸めた比べと丸めない比べ", dict(units=len(el), cond_differs=n(el, "fx_cond", "fx_unr_cond"), win_differs=n(el, "fx_win", "fx_unr_win"), win_differs_where_fx_enters=n([u for u in el if u["fx_cond"]], "fx_win", "fx_unr_win"),
                                    units_all_gate_passed=len(g), cond_differs_all_gate_passed=n(g, "fx_cond", "fx_unr_cond"), win_differs_all_gate_passed=n(g, "fx_win", "fx_unr_win")))])
    T["(8) 研究が数えていない本"] = uncounted_table(us)
    sw, cd = disagreement_lists(us); T["(10) 入れ替わった本"], T["(10) 条件が食い違った本"] = sw, cd
    return T
def exclusions(us):
    """外れた脚・日を理由ごとに、月ごとの数と日付で。理由が重なる時は 本数の段の順(FXCM の足 → 幅の門 → Deriv の足)で最初に当たったものに入れ、重なりの数を別に出す。"""
    out = collections.OrderedDict()
    for reason in ("FXCM の足なし", "幅の門", "Deriv の足なし"):
        x = [u for u in us if u["reason"] == reason]; legs = collections.OrderedDict()
        for u in x: legs.setdefault(u["leg"], []).append(u["night"])
        out[reason] = collections.OrderedDict(n=len(x), nights=len({u["night"] for u in x}), by_month=dict(sorted(collections.Counter(u["night"].strftime("%Y-%m") for u in x).items())), by_leg={k: len(v) for k, v in legs.items()},
                                              dates_by_leg={k: [str(d) for d in v] for k, v in legs.items()}, dates_short={k: short_dates(v) for k, v in legs.items()})
    out["幅の門"]["which_bar_over"] = {"%s %s" % k: v for k, v in sorted(collections.Counter((u["leg"], u["gate_over"]) for u in us if u["reason"] == "幅の門").items())}
    nd = [u for u in us if not u["dv_bars"]]
    out["Deriv の足が無い脚・日の全部"] = dict(n=len(nd), also_no_fxcm_bars=sum(not u["fx_bars"] for u in nd), also_gate=sum(u["fx_bars"] and not u["fx_gate"] for u in nd), nights=sorted({str(u["night"]) for u in nd}),
                                   only_ref_bar_missing=sum(1 for u in nd if u["tr"] and u["db"]["ref"] is None and u["db"]["entry"] and u["db"]["exit"]))
    return out
def leg_marks(us):
    """脚ごとの印(答えではない): (A) の脚で FXCM だけ勝ち − Deriv だけ勝ち が 4 以上なら「気になる脚」。FXCM だけ勝ちの多い順。"""
    out = []
    for g in dict.fromkeys(u["leg"] for u in us):
        x = [u for u in us if u["leg"] == g]; s = summarize(x); r = collections.OrderedDict(leg=g, both=s["both"], fx_only_win=s["fx_only_win"], dv_only_win=s["dv_only_win"], diff=s["fx_only_win"] - s["dv_only_win"], mark=s["fx_only_win"] - s["dv_only_win"] >= 4)
        for sea in ("summer", "winter"): y = summarize([u for u in x if u["season"] == sea]); r[sea] = dict(both=y["both"], fx_only_win=y["fx_only_win"], dv_only_win=y["dv_only_win"])
        out.append(r)
    return sorted(out, key=lambda r: -r["fx_only_win"])

# ================================================================ 手順 0c: 本数の段と暦の下書きの数
def step0c(form, us, info):
    o = collections.OrderedDict(ladder=collections.OrderedDict((k, ladder(x)) for k, x in splits(us))); chk = []; d = DRAFT[form]
    def c(item, mine, draft): chk.append(dict(item=item, mine=mine, draft=draft, same=mine == draft))
    n = lambda x, k: sum(u[k] for u in x); leg = lambda g: [u for u in us if u["leg"] == g]; night = [u for u in us if u["kind"] == "night"]
    if form == "A":
        L = ladder(us); summer = [u for u in us if u["season"] == "summer"]; winter = [u for u in us if u["season"] == "winter"]
        for item, mine, k in (("暦の脚・日", L["calendar"], "calendar"), ("暦の夜", L["nights_calendar"], "nights"), ("暦の夜(夏)", len({u["night"] for u in summer}), "nights_summer"), ("FXCM の足あり", L["fx_bars"], "fx_bars"), ("幅の門を通る", L["gate"], "gate"),
                              ("幅の門を通る(冬)", n(winter, "fx_gate"), "gate_winter"), ("幅の門を通る(夏)", n(summer, "fx_gate"), "gate_summer"), ("門を通る脚・日のある夜", L["nights_gate"], "nights_gate"),
                              ("門を通る脚・日のある夜(夏)", len({u["night"] for u in summer if u["fx_gate"]}), "nights_gate_summer")): c(item, mine, d[k])
        for g, (a, b) in d["legs"].items():
            c(g + " FXCM の足あり", n(leg(g), "fx_bars"), a); c(g + " 幅の門を通る", n(leg(g), "fx_gate"), b); c(g + " 夏に幅の門を通る", sum(u["fx_gate"] for u in leg(g) if u["season"] == "summer"), d["summer_gate"][g])
    elif form == "B":
        c("夜の 5 本 幅の門を通る", n(night, "fx_gate"), d["gate"]); c("夜の 5 本 門を通る脚・日のある夜", ladder(night)["nights_gate"], d["nights_gate"])
        for g, (a, b) in d["legs"].items(): c(g + " FXCM の足あり", n(leg(g), "fx_bars"), a); c(g + " 幅の門を通る", n(leg(g), "fx_gate"), b)
        for item, k, v in (("ACM10 月曜", "calendar", len(leg("ACM10"))), ("ACM10 FXCM の足あり", "fx_bars", n(leg("ACM10"), "fx_bars")), ("ACM10 幅の門を通る", "gate", n(leg("ACM10"), "fx_gate"))): c(item, v, d["acm"][k])
    elif form == "C":
        nights = {u["night"] for u in us}; c("水曜の夜", len(nights), d["nights"]); c("夏の夜", sum(us_dst(x) for x in nights), d["nights_summer"]); c("冬の夜", sum(not us_dst(x) for x in nights), d["nights_winter"])
        for g, pair, *_ in C_LEGS:
            c(pair + " FXCM の足あり", n(leg(g), "fx_bars"), d["fx_nights_gbpchf"] if pair == "GBPCHF" else d["fx_nights"]); want = 0 if pair in ("EURJPY", "EURUSD") else d["nights"]
            c(pair + " 金利の門の中の夜", info[g]["in_gate"], want); c(pair + " 金利の門の中の夜(表の日付 < NY の日付)", info[g]["in_gate_if_table_date_lt"], want)
    else:
        c("ゴトー日", len({u["night"] for u in us}), d["days"])
        for p in D_PAIRS: c(p + " 3 本そろう日", n(leg(p), "fx_bars"), d["fx_days"])
    o["draft_check"], o["draft_differences"], o["exclusions"], o["calendar_info"] = chk, [x for x in chk if not x["same"]], exclusions(us), info
    return o

# ================================================================ 手順 0d: 校正(何も選ばない。再現の具合を報告するだけ)
def read_cols(path, cols):
    """csv から、名前を挙げた列だけを取り出す(金額の列は取り出さない)。"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.reader(f); head = next(rd); ix = {c: head.index(c) for c in cols}
        return [dict({c: r[i] for c, i in ix.items()}, row_no=n) for n, r in enumerate(rd, 1)]
class CalibCandles:
    """校正で使う足。通貨ごとに使ってよい日の範囲(CALIB_DAYS)の中でファイルのある日だけを読む。読み方は主の計算と同じ。"""
    def __init__(self, root, spec):
        self.dv, self.used = {}, collections.OrderedDict()
        for part in spec.split(","):
            sym, a, b = part.split(":"); v = self.dv[sym] = Deriv(root, sym, dt.date.fromisoformat(a), dt.date.fromisoformat(b))
            self.used[sym] = dict(first=a, last=b, files_json_gz=len(v.files), candles=len(v.bars), sha256_of_list=sha_text(list_text(v.files)))
    def saved(self, sym, d): return sym in self.dv and self.dv[sym].days.get(d, {}).get("state") == "file"
    def at(self, sym, t): return self.dv[sym].at(t)
def read_ticks(path, sc):
    with open(path, encoding="utf-8") as f: h = json.loads(f.read(), parse_float=Decimal).get("history") or {}
    return [(int(t), to_ticks(p, sc)) for t, p in zip(h.get("times") or [], h.get("prices") or [])]
def k7_eval(sym, t, dur, call, t_buy, ticks_dir):
    """(k7) 定刻 t から買いの応答の時刻までの各秒 s を処理の時刻と仮定: 建て値 = s より後の最初のティック、判定値 = s + 長さ 以前の最後のティック。"""
    a, z, sc = epoch(t), epoch(t) + dur * 60, scale(sym[3:]); f1, f2 = (os.path.join(ticks_dir, "%s_%d_%d.json" % (sym, x - 15, x + 75)) for x in (a, z))
    if not (os.path.exists(f1) and os.path.exists(f2)): return dict(status="窓のファイルなし")
    w1, w2 = read_ticks(f1, sc), read_ticks(f2, sc); delay = epoch(t_buy) - a; by = []
    for s in range(0, delay + 1):
        e = next((p for x, p in w1 if x > a + s), None); q = [p for x, p in w2 if x <= z + s]; x = q[-1] if q else None
        by.append((s, e, x, None if e is None or x is None else int(x > e if call else x < e)))
    first = lambda w, o: next((p for x, p in w if o <= x < o + 60), None)                  # その分の最初のティック
    return dict(status="ok" if delay >= 0 else "買いの応答が定刻より前", delay_s=delay, by_s=by, ticks=(len(w1), len(w2)), first_tick_t=first(w1, a), first_tick_exit=first(w2, z))
def calib_trades(rows, CC, ticks_dir):
    out, S, L, legdays = [], collections.Counter(), collections.defaultdict(list), collections.OrderedDict()
    for r in rows:
        r["base"], _, k = r["leg"].partition("#"); r["k"] = int(k or 1); legdays.setdefault((r["date"], r["base"]), []).append(r)
    for (date, base), rs in legdays.items():
        rs.sort(key=lambda r: r["k"]); one = rs[0]; sym = one["symbol"]; sc, nd = scale(sym[3:]), digits(sym[3:]); bought = bool(one["contract_id"]); S["legdays"] += 1; S["bought" if bought else "skipped"] += 1
        if base not in LEG_DEF or int(one["duration_min"]) != LEG_DEF[base][1] or one["contract_type"] != "CALL": raise ValueError("脚の定義と合わない記録: %s %s" % (date, base))
        (h, m), dur, has_cond = LEG_DEF[base]; j = dt.date.fromisoformat(date); t = dt.datetime(j.year, j.month, j.day, h, m) - dt.timedelta(hours=9); tx = t + dt.timedelta(minutes=dur); S["conditional"] += has_cond
        saved = CC.saved(sym, t.date()); S["usable"] += saved; S["usable_bought"] += saved and bought; S["usable_conditional"] += saved and has_cond
        if not saved: L["no_candle_day"].append("%s %s" % (date, base))
        c = {k: CC.at(sym, x) if saved else None for k, x in (("t", t), ("t-1", t - ONE_MIN), ("t+1", t + ONE_MIN), ("x", tx), ("x-1", tx - ONE_MIN), ("x+1", tx + ONE_MIN), ("ref", t - dt.timedelta(minutes=240)))}
        f = lambda v: "" if v is None else "%.*f" % (nd, v / sc)
        rep = {n: (c[a][i], c[b][i]) for n, a, b, i in (("main", "t", "x", 0), ("s1", "t-1", "x-1", 3), ("s2", "t+1", "x+1", 0)) if c[a] and c[b]}      # (建て値, 判定値)
        for r in rs:
            o = collections.OrderedDict(source="trades", row_no=r["row_no"], key="%s %s" % (date, r["leg"]), symbol=sym, contract_no=r["k"], t_sched_utc=t.strftime("%Y-%m-%d %H:%M"), t_event_utc=r["t_buy_utc"],
                                        actual="bought" if r["contract_id"] else "skipped", status=r["status"] if r["status"] in ("won", "lost") else "", candle_day_saved=int(saved), spot=r["spot"], ref_record=r["ref_spot"]); out.append(o)
            late = "" if r is one else "_later"; S["rows"] += 1; key = o["key"]
            if r is one and bought:                                    # (k7) 1 本目の契約だけ。足の保存に関係なく窓があれば計算し、足の無い日の分は別に並べる
                k7 = k7_eval(sym, t, dur, True, dt.datetime.strptime(r["t_buy_utc"], "%Y-%m-%d %H:%M:%S"), ticks_dir); g = "k7" if saved else "k7x"; o["k7_status"] = k7["status"]
                if k7["status"] != "ok" or r["status"] not in ("won", "lost"): S[g + "_unreadable"] += 1; L[g + "_unreadable"].append("%s(%s)" % (key, k7["status"]))
                else:
                    act = int(r["status"] == "won"); ws = [w for *_, w in k7["by_s"] if w is not None]; S[g + "_n"] += 1; S[g + "_seconds_without_tick"] += len(k7["by_s"]) - len(ws)
                    o["k7_delay_s"], o["k7_ticks"] = k7["delay_s"], "%d/%d" % k7["ticks"]; o["k7_entry_by_s"], o["k7_exit_by_s"] = (" ".join("%d:%s" % (v[0], f(v[i])) for v in k7["by_s"]) for i in (1, 2))
                    o["k7_win_by_s"] = " ".join("%d:%s" % (v[0], "?" if v[3] is None else "LW"[v[3]]) for v in k7["by_s"]); o["k7_some_s_matches"], o["k7_result_varies_with_s"] = int(act in ws), int(len(set(ws)) > 1)
                    if act not in ws: S[g + "_no_match"] += 1; L[g + "_no_match"].append(key)
                    if len(set(ws)) > 1: S[g + "_varies"] += 1; L[g + "_varies"].append(key)
                    for n, cc in (("t", c["t"]), ("exit", c["x"])):
                        if cc and k7["first_tick_" + n] is not None:
                            same = cc[0] == k7["first_tick_" + n]; S["k7_open_%s_n" % n] += 1; S["k7_open_%s_same" % n] += same; o["k7_first_tick_" + n], o["k7_open_%s_same" % n] = f(k7["first_tick_" + n]), int(same)
                            if not same: L["k7_open_%s_differs" % n].append("%s(始値 %s・最初のティック %s)" % (key, f(cc[0]), f(k7["first_tick_" + n])))
            if not saved: S["rows_no_candle_day"] += 1; continue
            if has_cond:                                               # (k1) 4 時間前の値 = 始値(t − 240 分)
                o["k1_open_t_minus_240"] = f(c["ref"][0]) if c["ref"] else ""
                if not r["ref_spot"]: o["k1"] = "記録に値なし"; S["k1_no_record" + late] += 1
                elif not c["ref"]: o["k1"] = "4 時間前の足なし"; S["k1_no_candle" + late] += 1
                else:
                    same = to_ticks(r["ref_spot"], sc) == c["ref"][0]; o["k1"] = "一致" if same else "不一致"; S["k1_n" + late] += 1; S["k1_mismatch" + late] += not same
                    if not same: L["k1_mismatch" + late].append(key)
            if r["spot"]:                                              # (k2) 提示の値: 定刻の分の 安値〜高値 の中、または 終値(t − 1 分)と同じ
                if not c["t"]: o["k2"] = "定刻の分の足なし"; S["k2_no_candle"] += 1
                else:
                    p = to_ticks(r["spot"], sc); inr = c["t"][2] <= p <= c["t"][1]; prev = bool(c["t-1"]) and p == c["t-1"][3]; o["k2"] = "中(安値〜高値)" if inr else "中(前の終値と同じ)" if prev else "外れ"
                    o["k2_low"], o["k2_high"], o["k2_open_t"], o["k2_close_t_minus_1"] = f(c["t"][2]), f(c["t"][1]), f(c["t"][0]), f(c["t-1"][3]) if c["t-1"] else ""; o["k2_spot_minus_open_pip"] = "%.1f" % ((p - c["t"][0]) / 10)
                    S["k2_n"] += 1; S["k2_in_range"] += inr; S["k2_prev_close_only"] += prev and not inr; S["k2_equal_open"] += p == c["t"][0]; L["k2_diff"].append(2 * (p - c["t"][0]))
                    if not inr and not prev: S["k2_miss"] += 1; L["k2_miss"].append(key)
            if has_cond and r is one:                                  # (k3) 条件: 始値(t) < 始値(t − 240 分) と、実際(買った / 見送った)
                if not c["t"] or not c["ref"]: o["k3"] = "足なし"; S["k3_no_candle"] += 1
                else:
                    gap = abs(to_ticks(r["spot"], sc) - to_ticks(r["ref_spot"], sc)) if r["spot"] and r["ref_spot"] else None; rc = c["t"][0] < c["ref"][0]; S["k3_n"] += 1
                    S["k3_gap_lt_2pip"] += gap is not None and gap < 20; S["k3_gap_lt_1pip"] += gap is not None and gap < 10; o["k3_substitute_cond"], o["k3_record_abs_pip"] = int(rc), "" if gap is None else "%.1f" % (gap / 10)
                    clear = gap is not None and gap >= 20; o["k3"] = "同じ" if rc == bought else "はっきりした食い違い" if clear else "食い違い(2.0 pip 未満)"
                    if rc != bought: S["k3_diff"] += 1; S["k3_clear"] += clear; L["k3_diff"].append("%s(実際 %s・置き換え %s・記録の差 %s pip)" % (key, "買った" if bought else "見送った", "建てる" if rc else "建てない", o["k3_record_abs_pip"]))
            if r["status"] in ("won", "lost"):                         # (k4) 勝ち負け: 1 本目で見る(2 本目・3 本目は別に数える)
                act = r["status"] == "won"
                for n in ("main", "s1", "s2"):
                    if n not in rep: o["k4_" + n] = "足なし"; S["k4_%s_no_candle%s" % (n, late)] += 1; continue
                    e, x = rep[n]; w = x > e; clear = abs(x - e) >= 20; S["k4_%s_n%s" % (n, late)] += 1
                    o["k4_%s_entry" % n], o["k4_%s_exit" % n], o["k4_%s_win" % n], o["k4_%s_abs_pip" % n] = f(e), f(x), int(w), "%.1f" % (abs(x - e) / 10); o["k4_" + n] = "同じ" if w == act else "はっきりした食い違い" if clear else "食い違い(2.0 pip 未満)"
                    if w != act: S["k4_%s_diff%s" % (n, late)] += 1; S["k4_%s_clear%s" % (n, late)] += clear; L["k4_%s_diff%s" % (n, late)].append("%s(実際 %s・置き換えの値幅 %+.1f pip)" % (key, "勝ち" if act else "負け", (x - e) / 10))
    return out, S, L
def calib_quotes(qrows, frows, CC):
    out, S, L = [], collections.Counter(), collections.defaultdict(list)
    for r in qrows:                                                    # (k5) 時刻の秒が 5 以上の行: 提示の値がその分の足の 安値〜高値 の中か
        sym = r["symbol"]; o = collections.OrderedDict(source="quotes", row_no=r["row_no"], key="%s %s %s" % (r["t_utc"], r["spec"], r["contract_type"]), symbol=sym, t_event_utc=r["t_utc"], spot=r["spot"]); out.append(o); S["rows"] += 1
        tt = dt.datetime.strptime(r["t_utc"], "%Y-%m-%d %H:%M:%S")
        if not r["spot"]: o["k5"] = "値なし"; S["no_value"] += 1; continue
        if tt.second < 5: o["k5"] = "秒が 5 未満"; S["second_lt_5"] += 1; continue
        o["candle_day_saved"] = int(CC.saved(sym, tt.date()))
        if not o["candle_day_saved"]: o["k5"] = "その日の足が保存に無い"; S["no_candle_day"] += 1; S["no_candle_day " + sym] += 1; continue
        c = CC.at(sym, tt.replace(second=0)); sc, nd = scale(sym[3:]), digits(sym[3:])
        if not c: o["k5"] = "その分の足なし"; S["no_candle_minute"] += 1; L["no_candle_minute"].append(o["key"] + " " + sym); continue
        p = to_ticks(r["spot"], sc); inr = c[2] <= p <= c[1]; o["k5"] = "中" if inr else "外れ"; o["k5_low"], o["k5_high"] = "%.*f" % (nd, c[2] / sc), "%.*f" % (nd, c[1] / sc); S["n"] += 1; S["n " + sym] += 1
        if not inr: S["miss"] += 1; L["miss"].append("%s %s(外へ %.1f pip)" % (o["key"], sym, (p - c[1] if p > c[1] else c[2] - p) / 10))
    for r in frows:                                                    # px_m60・px_fix は、その時刻 T の 終値(T − 1 分)か 始値(T)と同じはず
        sym = r["symbol"]; o = collections.OrderedDict(source="fix_quotes", row_no=r["row_no"], key=r["fix_utc"], symbol=sym, t_event_utc=r["fix_utc"]); out.append(o); T = dt.datetime.strptime(r["fix_utc"], "%Y-%m-%d %H:%M"); S["fix_rows"] += 1
        o["candle_day_saved"] = int(CC.saved(sym, T.date()))
        if not o["candle_day_saved"]: o["k5"] = "その日の足が保存に無い"; S["fix_no_candle_day"] += 1; continue
        sc, nd = scale(sym[3:]), digits(sym[3:]); S["fix_checked"] += 1; bad = 0
        for col, tt in (("px_m60", T - dt.timedelta(minutes=60)), ("px_fix", T)):
            if not r[col]: o["k5_" + col] = "値なし"; continue
            a, b, p = CC.at(sym, tt - ONE_MIN), CC.at(sym, tt), to_ticks(r[col], sc); ec, eo = bool(a) and p == a[3], bool(b) and p == b[0]; S["fix_values"] += 1
            o["k5_%s_values" % col] = "記録 %s・終値(T−1分) %s・始値(T) %s" % (r[col], "%.*f" % (nd, a[3] / sc) if a else "—", "%.*f" % (nd, b[0] / sc) if b else "—")
            kind = "both" if ec and eo else "close_only" if ec else "open_only" if eo else "neither"; S["fix_" + kind] += 1; bad |= kind == "neither"; o["k5_" + col] = {"both": "両方と同じ", "close_only": "終値(T−1分)と同じ", "open_only": "始値(T)と同じ", "neither": "どちらとも違う"}[kind]
        S["fix_rows_neither"] += bad
        if bad: L["fix_neither"].append("%s %s" % (r["fix_utc"], sym))
    return out, S, L
def step0d(a):
    CC = CalibCandles(a.deriv, a.calib_days); o = collections.OrderedDict(candles_used=CC.used)
    tr = read_cols(a.trades, ("date", "leg", "symbol", "contract_type", "duration_min", "t_buy_utc", "spot", "ref_spot", "contract_id", "status", "note")); reg = [r for r in tr if dt.date.fromisoformat(r["date"]) <= REG_TRADE_LAST_JST]; new = [r for r in tr if dt.date.fromisoformat(r["date"]) > REG_TRADE_LAST_JST]
    q, x = read_cols(a.quotes, ("t_utc", "spec", "symbol", "contract_type", "spot")), read_cols(a.fix_quotes, ("fix_utc", "symbol", "px_m60", "px_fix")); rows, S, L = calib_trades(reg, CC, a.ticks); rq, Q, M = calib_quotes(q[:REG_QUOTE_ROWS], x[:REG_FIX_ROWS], CC)
    pct = lambda n, d: round(100 * n / d, 2) if d else None
    o["records"] = dict(trade_rows=len(reg), legdays=S["legdays"], legdays_bought=S["bought"], contracts=sum(bool(r["contract_id"]) for r in reg), legdays_skipped=S["skipped"], legdays_conditional=S["conditional"], skip_notes=dict(collections.Counter(re.sub(r"\d+", "N", r["note"]) for r in reg if not r["contract_id"])),
                        legdays_without_candle_day=L["no_candle_day"], rows_without_candle_day=S["rows_no_candle_day"], quote_rows=len(q[:REG_QUOTE_ROWS]), fix_rows=len(x[:REG_FIX_ROWS]))
    o["k1"] = dict(legdays=S["k1_n"], mismatch=S["k1_mismatch"], mismatch_list=L["k1_mismatch"], no_candle_at_t_minus_240=S["k1_no_candle"], no_record=S["k1_no_record"], later_contracts=dict(n=S["k1_n_later"], mismatch=S["k1_mismatch_later"]), line="不一致が 2 脚・日以上", bad=S["k1_mismatch"] >= 2)
    o["k2"] = dict(rows=S["k2_n"], miss=S["k2_miss"], miss_pct=pct(S["k2_miss"], S["k2_n"]), miss_list=L["k2_miss"], in_low_high=S["k2_in_range"], in_by_previous_close_only=S["k2_prev_close_only"], no_candle_at_t=S["k2_no_candle"], spot_equals_open=S["k2_equal_open"], spot_minus_open_pip=dist20(L["k2_diff"]), line="外れが行の 5% 以上", bad=S["k2_miss"] * 100 >= 5 * S["k2_n"] > 0)
    o["k3"] = dict(legdays=S["k3_n"], differs=S["k3_diff"], clear=S["k3_clear"], differs_list=L["k3_diff"], no_candle=S["k3_no_candle"], record_gap_lt_2pip=S["k3_gap_lt_2pip"], record_gap_lt_1pip=S["k3_gap_lt_1pip"], line="はっきりした食い違いが 2 脚・日以上", bad=S["k3_clear"] >= 2)
    o["k4"] = collections.OrderedDict((n, dict(legdays=S["k4_%s_n" % n], differs=S["k4_%s_diff" % n], clear=S["k4_%s_clear" % n], differs_list=L["k4_%s_diff" % n], no_candle=S["k4_%s_no_candle" % n],
                                               later_contracts=dict(n=S["k4_%s_n_later" % n], differs=S["k4_%s_diff_later" % n], clear=S["k4_%s_clear_later" % n], differs_list=L["k4_%s_diff_later" % n]))) for n in ("main", "s1", "s2")); o["k4"].update(line="主の置き換えのはっきりした食い違いが 2 脚・日以上", bad=S["k4_main_clear"] >= 2)
    o["k5"] = dict(rows_checked=Q["n"], miss=Q["miss"], miss_pct=pct(Q["miss"], Q["n"]), miss_list=M["miss"], rows_total=Q["rows"], no_value=Q["no_value"], second_lt_5=Q["second_lt_5"], no_candle_day=Q["no_candle_day"], no_candle_day_by_symbol={k[14:]: v for k, v in sorted(Q.items()) if k.startswith("no_candle_day ")},
                   checked_by_symbol={k[2:]: v for k, v in sorted(Q.items()) if k.startswith("n ")}, no_candle_minute=Q["no_candle_minute"], no_candle_minute_list=M["no_candle_minute"], line="外れが行の 5% 以上", bad=Q["miss"] * 100 >= 5 * Q["n"] > 0,
                   px_fix_check=dict(rows_total=Q["fix_rows"], rows_without_candle_day=Q["fix_no_candle_day"], rows_checked=Q["fix_checked"], values_checked=Q["fix_values"], same_as_open_T_only=Q["fix_open_only"], same_as_close_T_minus_1_only=Q["fix_close_only"], same_as_both=Q["fix_both"], values_neither=Q["fix_neither"], rows_neither=Q["fix_rows_neither"], neither_list=M["fix_neither"]))
    o["k6"] = "使えない(持ち主の機械での読み出しが要る)。建て値・判定値そのものは未照合"
    k7 = lambda g: dict(legdays=S[g + "_n"], no_second_matches=S[g + "_no_match"], no_match_list=L[g + "_no_match"], result_varies_with_second=S[g + "_varies"], varies_list=L[g + "_varies"], unreadable=L[g + "_unreadable"], seconds_without_tick=S[g + "_seconds_without_tick"])
    o["k7"] = dict(k7("k7"), open_t_vs_first_tick=dict(n=S["k7_open_t_n"], same=S["k7_open_t_same"], differs=L["k7_open_t_differs"]), open_exit_vs_first_tick=dict(n=S["k7_open_exit_n"], same=S["k7_open_exit_same"], differs=L["k7_open_exit_differs"]),
                   legdays_without_candle_day=k7("k7x"), line="どの秒を仮定しても実際の勝ち負けと合わない脚・日が 2 つ以上", bad=S["k7_no_match"] >= 2, bad_if_legdays_without_candle_day_added=S["k7_no_match"] + S["k7x_no_match"] >= 2)
    nt = collections.OrderedDict((os.path.basename(p), len(read_ticks(p, 1))) for p in sorted(glob.glob(os.path.join(a.ticks, "*.json")))); o["tick_windows"] = dict(files=len(nt), by_tick_count={str(k): v for k, v in sorted(collections.Counter(nt.values()).items())}, not_91={k: v for k, v in nt.items() if v != 91})
    o["usable"] = dict(legdays=S["usable"], bought=S["usable_bought"], conditional=S["usable_conditional"], line="校正に使えた脚・日が 20 に満たない", bad=S["usable"] < 20, bad_if_only_bought_counted=S["usable_bought"] < 20)
    o["bad_items"] = [k for k in ("k1", "k2", "k3", "k4", "k5", "k7", "usable") if o[k]["bad"]]; o["bad"] = bool(o["bad_items"]); late = []
    o["after_registration"] = dict(trade_rows=len(new), quote_rows=len(q[REG_QUOTE_ROWS:]), fix_rows=len(x[REG_FIX_ROWS:]), note="登録より後に増えた行(線の判定には入れない。あれば calib.csv に source = …_after で並べる)")
    if new: late += [dict(r, source=r["source"] + "_after") for r in calib_trades(new, CC, a.ticks)[0]]
    if len(q) > REG_QUOTE_ROWS or len(x) > REG_FIX_ROWS: late += [dict(r, source=r["source"] + "_after") for r in calib_quotes(q[REG_QUOTE_ROWS:], x[REG_FIX_ROWS:], CC)[0]]
    return o, rows + rq + late

# ================================================================ 形ごとのまとめ
def scope_A(us):
    """(A) の答えに必ず添える文(文面の「答えの及ぶ範囲」に、数えた本数を入れたもの)。"""
    s = summarize(us); n = lambda f: sum(1 for u in us if u["eligible"] and f(u)); two = n(lambda u: u["leg"] in ("UJ0430", "UJ0445")); both2 = n(lambda u: u["leg"] in ("UJ0430", "UJ0445") and u["cell"] == "both"); three = ("EJ02", "EJ04", "UJ05")
    nights = {g: n(lambda u: u["leg"] == g) for g in three}; summer = {g: n(lambda u: u["leg"] == g and u["season"] == "summer") for g in three}
    txt = ("(A) の答えは対象の脚・日(%d。両方が建てる本は %d)だけのもので、対象の %.0f%%・両方が建てる本の %.0f%% は UJ0430・UJ0445。EJ02・EJ04・UJ05 は対象が %s 夜(暦 %d 夜)で、夏は %s。この 3 本を夏の夜・幅の広い夜に建てることは、この測りでは裏づけも否定もされない。定刻の数秒後に建つことによる違いも見えていない。"
           % (s["eligible"], s["both"], 100 * two / max(1, s["eligible"]), 100 * both2 / max(1, s["both"]), "・".join(str(nights[g]) for g in three), s["nights_calendar"], "・".join(str(summer[g]) for g in three)))
    return dict(text=txt, eligible=s["eligible"], both=s["both"], eligible_UJ0430_UJ0445=two, both_UJ0430_UJ0445=both2, three_legs_nights=nights, three_legs_summer=summer)
def compute_form(f, U, INFO, RES, a):
    calib = RES["step0d"]; us = U[f]; o = collections.OrderedDict(); ans = [u for u in us if u["group"] in ("Anight", "Bnight", "Cin", "D4")]      # 答えを出す集合
    o["answer"] = answer(f, ans, all(RES["step0b"][p]["ok"] for p in FORM_PAIRS[f]), calib, a.boot, a.seed)
    if "stats" not in o["answer"]: return o
    o["tables"] = tables(f, ans); o["exclusions"] = exclusions(ans); o["fxcm_ask_below_bid_legdays"] = dict(calendar=sum(u["fx_inverted"] for u in ans), eligible=sum(u["fx_inverted"] for u in ans if u["eligible"]))
    st = lambda x, w=MAIN: dict(pub(summarize(x, w)), bootstrap=bootstrap(summarize(x, w), a.boot, a.seed))
    if f == "A": o["leg_marks"] = leg_marks(ans); o["scope"] = scope_A(ans)
    if f == "B":
        acm = [u for u in us if u["group"] == "ACM10"]; o["ACM10"] = dict(stats=st(acm), tables=tables("B", acm), exclusions=exclusions(acm)); o["(9) 夜の 12 本まとめ"] = st(U["A"] + ans)
    if f == "C":
        out = [u for u in us if u["group"] == "Cout"]; o["門の外(並べるだけ)"] = dict(tables=tables("C", out), exclusions=exclusions(out)) if out else None; m, s = summarize(ans), summarize(ans, STRICT)
        o["(9) 厳しい側との差"] = dict(deriv_minus_strict_pt=rnd(100 * s["R"], 4), deriv_minus_mid_pt=rnd(100 * m["R"], 4), deriv_winrate_pct=rnd(100 * m["both_dv_winrate"]), fxcm_mid_winrate_pct=rnd(100 * m["both_fx_winrate"]), fxcm_strict_winrate_pct=rnd(100 * s["both_fx_winrate"]),
                                note="研究が合否に使った数字より Deriv が下" if s["R"] < 0 else "") if m["both"] else None
        # 「同じ通貨の逆向きが開いている朝は見送り」: JST の木曜の本口座の USDJPY の脚のどれかで、Deriv の置き換え(主)の条件が成り立つ夜(幅の門は見ない。足が無い脚は建たなかったものとする)
        skip = {u["night"] - dt.timedelta(days=1) for u in U["A"] if u["pair"] == "USDJPY" and u["dv_bars"] and u["dv_cond"] and u["leg"] in (("UJ0430", "UJ0445") if u["season"] == "summer" else ("UJ05", "UJ0515", "UJ0545"))}
        kept = [u for u in ans if u["pair"] != "USDJPY" or u["night"] not in skip]; c2, l2 = classify(summarize(kept), FORM_L["C"], ("R",))
        o["逆向きの朝の見送りを入れた場合(並べるだけ)"] = dict(skipped_nights=sorted(str(u["night"]) for u in ans if u["pair"] == "USDJPY" and u["night"] in skip), stats=st(kept), usdjpy=st([u for u in kept if u["pair"] == "USDJPY"]), label_if_applied=l2)
    if f == "D":
        p3 = [u for u in us if u["pair"] != "AUDJPY"]; o["(9) 3 通貨こみ"], o["(9) 3 通貨こみ 遅れの形どうし"], o["(9) 4 通貨こみ 遅れの形どうし"] = st(p3), st(p3, S2), st(us, S2); el = [u for u in us if u["eligible"]]
        o["信号 (1) の食い違い"] = dict(eligible=len(el), differs=sum(u["fx_sig1"] != u["dv_sig1"] for u in el), differs_on_days_without_stock_up=sum(u["fx_sig1"] != u["dv_sig1"] and not u["spx_up"] and not u["stale"] for u in el), fxcm_sig1=sum(u["fx_sig1"] for u in el), deriv_sig1=sum(u["dv_sig1"] for u in el))
    if INFO.get(f): o["calendar_info"] = INFO[f]
    return o

# ================================================================ 出力
ROW_COLS = ("form", "leg", "night", "symbol", "season", "t_utc", "fx_bars", "fx_filter_ok", "deriv_bars", "eligible", "fx_ref", "fx_entry", "fx_exit", "fx_cond", "fx_win", "dv_ref", "dv_entry", "dv_exit", "dv_cond", "dv_win", "cell",
            "s1_bars", "s1_ref", "s1_entry", "s1_exit", "s1_cond", "s1_win", "s1_cell", "s2_bars", "s2_ref", "s2_entry", "s2_exit", "s2_cond", "s2_win", "s2_cell", "s2_fx_cond", "s2_fx_win",
            "fx_strict_win", "fx_unr_cond", "fx_unr_win", "exclude_reason", "gate_over", "fx_ref_bid", "fx_ref_ask", "fx_entry_bid", "fx_entry_ask", "fx_exit_bid", "fx_exit_ask", "contract_type", "duration_min", "group")
def row_of(u):
    o = dict(form=u["form"], leg=u["leg"], night=str(u["night"]), symbol=u["sym"], season=u["season"], t_utc=u["t"].strftime("%Y-%m-%d %H:%M"), fx_filter_ok=u["fx_gate"], deriv_bars=u["dv_bars"], exclude_reason=u["reason"], contract_type=u["ct"], duration_min=u["dur"])
    for k in ROW_COLS:
        if k in o or k not in u: continue
        o[k] = show(u, u[k], "fx" if k.startswith("fx") else "dv") if k.split("_")[-1] in ("ref", "entry", "exit") else u[k]
    for k, b in u["fb"].items(): o["fx_%s_bid" % k], o["fx_%s_ask" % k] = (b.bs, b.as_) if b else ("", "")
    return o
def write_csv(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(cols)
        for r in rows: w.writerow(["" if r.get(k) is None else r[k] for k in cols])
def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__)); ap = argparse.ArgumentParser(description="Q225: FXCM と Deriv の 1 分足の突き合わせ(登録文面どおり)")
    for k in ("--fxcm", "--deriv", "--trades", "--ticks", "--out"): ap.add_argument(k, required=True)
    ap.add_argument("--fxcm-old", default=""); ap.add_argument("--quotes", default=os.path.join(here, "deriv", "deriv_quotes.csv")); ap.add_argument("--fix-quotes", default=os.path.join(here, "deriv", "deriv_fix_quotes.csv")); ap.add_argument("--calendars", default=os.path.join(here, "calendars"))
    ap.add_argument("--ops", default=""); ap.add_argument("--forms", default="A"); ap.add_argument("--stop-after", default="", choices=("", "0a", "0b", "0c", "0d")); ap.add_argument("--calib-days", default=CALIB_DAYS); ap.add_argument("--freeze-check", default="")
    ap.add_argument("--boot", type=int, default=10000); ap.add_argument("--seed", type=int, default=225); a = ap.parse_args(argv); forms = [f.strip().upper() for f in a.forms.split(",") if f.strip()]
    if not forms or any(f not in "ABCD" for f in forms): ap.error("--forms は A,B,C,D から")
    os.makedirs(a.out, exist_ok=True); RES = collections.OrderedDict(row="Q225", forms=forms, period=[str(D0), str(D1)], stop_after=a.stop_after)
    # (B) は夜の 12 本まとめに、(C) は「逆向きの朝の見送り」を入れた場合に、(A) の脚も要る
    pairs = list(dict.fromkeys(p for f in forms for p in FORM_PAIRS[f] + (FORM_PAIRS["A"] if f in "BC" else ()))); two = dt.timedelta(days=2)
    FX = {p: Fxcm([a.fxcm, a.fxcm_old], p, D0 - two, D1 + two) for p in pairs}; DV = {"frx" + p: Deriv(a.deriv, "frx" + p) for p in pairs}; RES["fxcm_read"] = collections.OrderedDict((p, FX[p].info) for p in pairs)
    U, INFO, cal = collections.OrderedDict(), {}, []
    def finish():
        if U and all("cell" in u for v in U.values() for u in v):
            rs = [u for f in forms for u in sorted(U[f], key=lambda u: (u["night"], u["t"], u["order"]))]; write_csv(os.path.join(a.out, "rows.csv"), ROW_COLS, [row_of(u) for u in rs])
            write_csv(os.path.join(a.out, "excluded.csv"), ("form", "leg", "night", "t_utc", "season", "exclude_reason", "gate_over", "fx_bars", "fx_filter_ok", "deriv_bars", "cell"), [row_of(u) for u in rs if not u["eligible"]])
        if cal: write_csv(os.path.join(a.out, "calib.csv"), list(dict.fromkeys(k for r in cal for k in r)), cal)
        with open(os.path.join(a.out, "result.json"), "w", encoding="utf-8") as f: json.dump(RES, f, ensure_ascii=False, indent=1)
        print("書き出し:", a.out); return 0
    # ---- 0a
    RES["step0a"] = collections.OrderedDict((s, step0a(v)) for s, v in DV.items())
    for s, r in RES["step0a"].items():
        txt = list_text(DV[s].files + DV[s].none_files); print("0a %s: ファイル %d(足 %d・.none %d)・足の総数 %d・一覧の sha256 %s" % (s, r["files_all"], r["files_json_gz"], r["files_none"], r["candles_total"], r["sha256_of_list"]))
        if a.freeze_check:
            p = os.path.join(a.freeze_check, "freeze_%s.txt" % s)
            if os.path.exists(p) and open(p, encoding="utf-8").read() != txt: raise SystemExit("固定した保存から足が変わっている: " + s)
        with open(os.path.join(a.out, "freeze_%s.txt" % s), "w", encoding="utf-8") as f: f.write(txt)
    if a.stop_after == "0a": return finish()
    # ---- 0b
    RES["step0b"] = collections.OrderedDict((p, step0b(FX[p], DV["frx" + p])) for p in pairs)
    for p, r in RES["step0b"].items(): print("0b %s: %s" % (p, "合格" if r["ok"] else "外れ"), {s: (r[s]["n"], dict(r[s].get("median_abs_diff_pip", {}))) for s in ("summer", "winter")})
    if a.stop_after == "0b": return finish()
    # ---- 0c
    if set(forms) & set("ABC"): U["A"] = gen_night("A", A_LEGS)
    if "B" in forms: U["B"] = gen_night("B", B_LEGS) + gen_acm()
    if "C" in forms: U["C"], INFO["C"] = gen_roll(load_rates(a.calendars))
    if "D" in forms: U["D"], INFO["D"] = gen_fix16(a.calendars, a.ops)
    for v in U.values():
        for u in v: u["sc"] = scale(u["pair"]); availability(u, FX, DV)
    RES["step0c"] = collections.OrderedDict((f, step0c(f, U[f], INFO.get(f))) for f in forms)
    for f, r in RES["step0c"].items(): x = r["ladder"]["全体"]; print("0c (%s): 暦 %d → FXCM の足 %d → 幅の門 %d → 対象 %d。暦の下書きの数と違う項目 %d / %d" % (f, x["calendar"], x["fx_bars"], x["gate"], x["eligible"], len(r["draft_differences"]), len(r["draft_check"])), r["draft_differences"])
    if a.stop_after == "0c": return finish()
    # ---- 0d
    RES["step0d"], cal = step0d(a); r = RES["step0d"]
    print("0d: k1 不一致 %d/%d・k2 外れ %d/%d・k3 食い違い %d(はっきり %d)/%d・k4 食い違い %d(はっきり %d)/%d・k5 外れ %d/%d・k7 合わない %d/%d・使えた脚・日 %d → 線に当たる項目 %s" % (r["k1"]["mismatch"], r["k1"]["legdays"], r["k2"]["miss"], r["k2"]["rows"], r["k3"]["differs"], r["k3"]["clear"], r["k3"]["legdays"],
          r["k4"]["main"]["differs"], r["k4"]["main"]["clear"], r["k4"]["main"]["legdays"], r["k5"]["miss"], r["k5"]["rows_checked"], r["k7"]["no_second_matches"], r["k7"]["legdays"], r["usable"]["legdays"], r["bad_items"] or "なし"))
    if a.stop_after == "0d": return finish()
    # ---- 主の計算(形ごとに 1 回)
    for v in U.values():
        for u in v: outcomes(u, FX, DV)
    for f in forms:
        RES[f] = compute_form(f, U, INFO, RES, a); x = RES[f]["answer"]; print("== (%s) 答え: %s" % (f, x["label_final"]), x["notes"])
        if "stats" in x: s = x["stats"]; print("   両方が建てる本 %d(夜 %d)・両方勝ち %d・FXCM だけ勝ち %d・Deriv だけ勝ち %d・両方負け %d / R %+.4f pt %s / T %s pt %s" % (s["both"], s["nights_both"], s["both_win"], s["fx_only_win"], s["dv_only_win"], s["both_lose"], s["R_pt"] or 0, s["R_90_pt"], s["T_pt"], s["T_90_pt"]))
    return finish()
if __name__ == "__main__": sys.exit(main())
