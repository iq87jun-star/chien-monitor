"""Q224: 月末のロンドン 16:00 の値決めの脚を、Deriv の 60 分 Rise/Fall に 1 分後の建てで置いた時の数え直し。登録の文面(ideas.csv の Q224)どおり。
新しい賭けではなく、ザオプションの月末の脚の 2 つ目の置き場の確かめ。金額は出さない(率・本数・比だけ)。発注はしない。
直後の群 = EURUSD・GBPUSD・AUDUSD の PUT と USDCHF・USDJPY の CALL(F + 1 分 → F + 61 分。S&P500 の月間の上げが 2.5% を超える月末だけ)。5 通貨こみで 1 つの合否。
直前の群 = USDCHF だけ(F − 59 分 → F + 1 分。株高の月は PUT、株高でない月は CALL)。F = 月末の日(月〜金の最後の日)のロンドン 16:00。
値 S = 買値の始値と売値の始値を、それぞれ 100000 倍(USDJPY は 1000 倍)して四捨五入した整数の和(0.5 pip = 10)。同値は負け。
読むもの: FXCM の 1 分足(2 つの置き場)、calendars/gspc_daily.json、to_live.py v1.63 の写し(london_last_bizday・london_bst・spx_mtd_state・V50 の線)、
          research の q185 → q126 → q125 の前半((p) の土台。読むだけ)、Deriv の 1 分足(並べる数字 (ix) だけ)、data/q224_london60_days.csv(暦の突き合わせ)。
順番(文面どおり): 暦と合図 → 足の有無(ここまで勝ち負けは見ない)→ 土台の再現(q185 の記録、(iv) の定刻の形)→ 主の数字と (a)〜(g)・(r)・結果の割り当て → 並べる数字 → (p)。
書くもの(<出力の置き場>): リポジトリに置ける小さい表(値段なし)= q224_units.csv(1 本 1 行の勝ち負け)・q224_conditions.csv・q224_placebo.csv・q224_p.csv・q224_summary.json。大きい物 = result.json(全部の数字)、rows.csv(1 行 = 群・日・通貨・数え方)、placebo.csv、compare.csv、並べるだけの明細(rows_display.csv・placebo_detail.csv・compare_detail.csv)。画面には日本語の一覧。
使い方: python3 -I -B q224_london60_deriv.py <FXCM(2016〜)> <FXCM(2012〜2016)> <to_live.py の写しの置き場> <gspc_daily.json> <足のキャッシュ pickle(無ければ作る)>
        <research の場所> <q125 形式のキャッシュ json(無ければ q125 が作る)> <Deriv の 1 分足の置き場(無ければ "-")> <出力の置き場> [<q224_london60_days.csv>]
キャッシュ・写し・出力の置き場はリポジトリの外にする。検算は q224_kensan.py(別に書いた数え直し)。
"""
import sys, os, csv, gzip, glob, json, math, pickle, hashlib, io, re, bisect, contextlib, calendar, traceback, datetime as dt, collections
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
sys.dont_write_bytecode = True
if len(sys.argv) < 10: print(__doc__); sys.exit(1)
F1, F0, OPS, GSPC, CACHE, RES, QCACHE, DERIV, OUT = sys.argv[1:10]
DAYSCSV = sys.argv[10] if len(sys.argv) > 10 else None
sys.path.insert(0, OPS); import to_live as L
P = lambda *a: print(*a, flush=True)

# ---------- 0. 登録の定数(結果を見て動かさない) ----------
PAIRS = ("EURUSD", "GBPUSD", "AUDUSD", "USDCHF", "USDJPY"); PRE3 = PAIRS[:3]
POST_SIDE = {"EURUSD": "PUT", "GBPUSD": "PUT", "AUDUSD": "PUT", "USDCHF": "CALL", "USDJPY": "CALL"}
SCALE = {p: (1000 if p == "USDJPY" else 100000) for p in PAIRS}
GROUPS = ("post", "pre"); GN = {"post": "直後", "pre": "直前"}; GL = {"post": "直後の群(5 通貨こみ)", "pre": "直前の USDCHF"}
D0, D1 = dt.date(2012, 1, 1), dt.date(2026, 11, 30)
HALF = dt.date(2021, 11, 30)                                                     # 前半 = この日まで
PER3 = (("2012-01〜2016-11", dt.date(2012, 1, 1), dt.date(2016, 11, 30)), ("2016-12〜2021-11", dt.date(2016, 12, 1), dt.date(2021, 11, 30)), ("2021-12〜2026-11", dt.date(2021, 12, 1), dt.date(2026, 11, 30)))
R12 = (dt.date(2025, 12, 1), dt.date(2026, 11, 30)); WIDE = dt.date(2015, 2, 15)  # 直近 12 か月、値決めの計算の窓が 1 分 → 5 分になった日
Q125_END = dt.date(2026, 8, 28)                                                  # q125・q126 の期間の終わり
LINES = (("低い水準", 5618, 5918, 0.780), ("高い水準", 5510, 5810, 0.815))        # 名前、分岐・合格線(1 万分率)、勝ちの取り分
LM = lambda h, m: h * 60 + m - 16 * 60                                           # ロンドンの時刻 → F(ロンドン 16:00)からの分
lab = lambda off: "%02d:%02d" % divmod(off + 16 * 60, 60)                        # F からの分 → ロンドンの時刻
FAKE_PRE = [LM(8, 1) + 20 * i for i in range(15)]; FAKE_POST = [LM(17, 11) + 10 * i for i in range(15)]   # 08:01〜12:41、17:11〜19:31
VAR = {"post": {"main": (1, 61), "delay1": (2, 62), "delay2": (3, 63), "ontime": (0, 60), "fixstop": (1, 60)},
       "pre": {"main": (-59, 1), "delay1": (-58, 2), "delay2": (-57, 3), "ontime": (-60, 0), "fixstop": (-59, 0)}}
OFFS = {o for v in VAR.values() for a in v.values() for o in a} | {t + k for t in FAKE_PRE + FAKE_POST for k in (0, 60)}
NEED_HM = {"%02d:%02d" % divmod(fh * 60 + o, 60) for o in OFFS for fh in (15, 16)}
UK_HOL = {dt.date(*x) for x in ((2013, 3, 29), (2018, 3, 30), (2024, 3, 29), (2015, 8, 31), (2020, 8, 31), (2026, 8, 31), (2021, 5, 31))}   # 文面の 7 日
GOODFRI = {dt.date(2013, 3, 29), dt.date(2018, 3, 30), dt.date(2024, 3, 29)}
DERIV_USE = ("USDJPY",)       # (ix) 計算の時点(2026-12-28)で数えると決めた通貨。残りは「無し」と書く(後からファイルが増えても、ここには足さない)
DERIV_ALSO = ()               # (ix) の参考として別に出す通貨。突き合わせの時に空にした(USDJPY のほかは「無し」)
WDJ = "月火水木金土日"
REG = []
def reg(item, want, got):
    """登録の文面に書いてある数と突き合わせる(勝ち負けを見る前の数だけ)。"""
    REG.append({"item": item, "registered": want, "got": got, "same": want == got}); return "登録どおり" if want == got else "★登録と違う(登録 %s)" % (want,)

# ---------- 1. 足(FXCM の 1 分足。DateTime の先頭 16 文字で引く) ----------
def q_int(s, sc): return int((Decimal(s) * sc).quantize(Decimal(1), rounding=ROUND_HALF_UP))
def build_cache():
    X = {p: {} for p in PAIRS}
    info = {"files": {}, "empty": [], "bad": [], "dup_same": {p: [] for p in PAIRS}, "dup_diff": [], "sec": 0, "dec": 0, "badrow": 0}
    for p in PAIRS:
        lines = {}; sc = SCALE[p]; nd = 3 if p == "USDJPY" else 5
        fs = sorted(glob.glob(os.path.join(F1, p + "_*.csv.gz"))) + sorted(glob.glob(os.path.join(F0, p + "_*.csv.gz")))   # 2016〜 の置き場を先に読む
        info["files"][p] = len(fs)
        for fn in fs:
            n = 0
            try:
                with gzip.open(fn, "rt", newline="") as f:
                    for line in f:
                        n += 1
                        if line[11:16] not in NEED_HM: continue
                        line = line.rstrip("\r\n"); r = line.split(","); k = r[0][:16]
                        if len(r) < 9 or k[2:3] != "/" or k[13:14] != ":": info["badrow"] += 1; continue
                        if r[0][16:] not in (":00.000", ":00", ""): info["sec"] += 1
                        if k in lines:                                   # 先に読んだ方(2016〜 の置き場)を使う
                            if lines[k] == line: info["dup_same"][p].append(k)
                            else: info["dup_diff"].append((p, k, lines[k], line))
                            continue
                        if len(r[1].partition(".")[2]) > nd or len(r[5].partition(".")[2]) > nd: info["dec"] += 1
                        X[p][k] = (q_int(r[1], sc), q_int(r[5], sc)); lines[k] = line
                if n <= 1: info["empty"].append(os.path.basename(fn))
            except Exception as e: info["bad"].append((os.path.basename(fn), repr(e)[:80], n))
    info["need_hm"] = sorted(NEED_HM)
    with open(CACHE, "wb") as f: pickle.dump((X, info), f)
if not os.path.exists(CACHE): build_cache()
with open(CACHE, "rb") as f: X, INFO = pickle.load(f)
if set(INFO.get("need_hm", [])) != NEED_HM: sys.exit("足のキャッシュが別の時刻の集合で作られている。消して作り直す: " + CACHE)

def bst(d): return L.london_bst(d)
def fix_utc(d): return dt.datetime(d.year, d.month, d.day, 15 if bst(d) else 16)       # F = ロンドン 16:00
def key(t): return t.strftime("%m/%d/%Y %H:%M")
def leg(group, p, d, side, oe, ox):
    """通貨 p・ロンドンの日 d・向き side・建て F + oe 分・判定 F + ox 分。2 本の足がちょうどその時刻にそろう時だけ ok(前後の足で代用しない)。"""
    F = fix_utc(d); te, tx = F + dt.timedelta(minutes=oe), F + dt.timedelta(minutes=ox); e, x = X[p].get(key(te)), X[p].get(key(tx))
    r = {"g": group, "p": p, "D": d, "side": side, "te": te, "tx": tx, "e": e, "x": x, "ok": e is not None and x is not None}
    if r["ok"]:
        sg = 1 if side == "CALL" else -1; se, sx = e[0] + e[1], x[0] + x[1]; df = sg * (sx - se)      # 買った向きに動いた幅(S の単位 = pip × 20)
        r.update(se=se, sx=sx, raw=sx - se, win=df > 0, w05=df > 10, w10=df > 20, wbid=sg * (x[0] - e[0]) > 0, wask=sg * (x[1] - e[1]) > 0)
    else: r["why"] = "建て・判定の足なし" if e is None and x is None else "建ての足なし" if e is None else "判定の足なし"
    return r
def T(legs, k="win"): return [(r["D"], r["p"], bool(r[k])) for r in legs if r["ok"]]     # 数えた本だけ (日, 通貨, 勝ち)

# ---------- 2. 暦 ----------
LD = [d for d in (L.london_last_bizday(y, m) for y in range(2012, 2027) for m in range(1, 13)) if D0 <= d <= D1]; LSET = set(LD)
LD_TXT = [max(dt.date(y, m, x) for x in range(1, calendar.monthrange(y, m)[1] + 1) if dt.date(y, m, x).weekday() < 5) for y in range(2012, 2027) for m in range(1, 13)]
LD_TXT = [d for d in LD_TXT if D0 <= d <= D1]
def nth(y, m, wd, n): a = dt.date(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (n - 1))
def bst_txt(d):   # 文面どおり: その年の 3 月の最後の日曜から、10 月の最後の日曜の前日まで
    ls = lambda m: max(dt.date(d.year, m, x) for x in range(1, 32) if dt.date(d.year, m, x).weekday() == 6)
    return ls(3) <= d <= ls(10) - dt.timedelta(days=1)
is1231 = lambda d: d.month == 12 and d.day == 31
MARK = {"英国の休業日": lambda d: d in UK_HOL, "聖金曜日": lambda d: d in GOODFRI, "12 月": lambda d: d.month == 12, "12 月 31 日": is1231, "感謝祭の翌日": lambda d: d == nth(d.year, 11, 3, 4) + dt.timedelta(days=1)}
ALLDAY = [D0 + dt.timedelta(days=i) for i in range((D1 - D0).days + 1)]; ALLWK = [d for d in ALLDAY if d.weekday() < 5]
CMP = [d for d in ALLWK if d not in LSET]                      # 月末でない月〜金
PRE3D = set()                                                   # 月末の前の 3 日(月〜金で数える)
for d in LD:
    x = d; k = 0
    while k < 3:
        x -= dt.timedelta(days=1)
        if x.weekday() < 5: PRE3D.add(x); k += 1

# ---------- 3. 合図(本番の spx_mtd_state と同じ) ----------
_raw = open(GSPC, "rb").read(); SHA = hashlib.sha256(_raw).hexdigest(); _res = json.loads(_raw)["chart"]["result"][0]; _cl = _res["indicators"]["quote"][0]["close"]
SPX = [(dt.datetime.fromtimestamp(t, dt.timezone.utc).date(), c) for t, c in zip(_res["timestamp"], _cl) if c is not None]
SD = [d for d, _ in SPX]; SCL = [c for _, c in SPX]
def sig_txt(d):
    """文面どおりの書き起こし(本番の関数との突き合わせ用)。"""
    first = dt.date(d.year, d.month, 1); i = bisect.bisect_left(SD, d) - 1; j = bisect.bisect_left(SD, first) - 1
    if i < 0 or j < 0 or SD[i] < first or (d - SD[i]).days > 5 or (first - SD[j]).days > 7: return None
    mtd = SCL[i] / SCL[j] - 1
    return {"ref": str(SD[i]), "base": str(SD[j]), "mtd_pct": round(mtd * 100, 2), "up": mtd > 0, "raw": mtd}
_SIG = {}
def sig(d):
    """本番の関数を正とする。取得失敗(日足が足りない・古い)は None。"""
    if d not in _SIG:
        a = bisect.bisect_left(SD, d - dt.timedelta(days=120)); b = bisect.bisect_right(SD, d + dt.timedelta(days=5))      # 結果が変わらない範囲だけ渡す(速さのため。全部を渡した時と同じことを下で確かめる)
        try: _SIG[d] = L.spx_mtd_state(SPX[a:b], d)
        except ValueError: _SIG[d] = None
    return _SIG[d]
def post_on(d): s = sig(d); return bool(s and s["up"] and s["mtd_pct"] > L.ME_POST_MIN)
def pre_side(d): s = sig(d); return None if s is None else ("PUT" if s["up"] else "CALL")

P("=" * 110); P("Q224  月末のロンドン 16:00 の脚を Deriv の 60 分へ(1 分後の建て)。期間 L = %s〜%s" % (D0, D1)); P("=" * 110)
assert L.VERSION == "1.63" and L.ME_POST_MIN == 2.5, "to_live.py は v1.63 の写しを渡す"
P("\n【0. 足の読み込みの点検】")
P("ファイル数 " + " ".join("%s %d" % (p, INFO["files"][p]) for p in PAIRS) + " / 見出しだけのファイル %d 個 %s / 読めないファイル %d 個 %s" % (len(INFO["empty"]), INFO["empty"], len(INFO["bad"]), INFO["bad"]))
P("秒が 00 でない行 %d、小数の桁が多い行 %d、壊れた行 %d、使う時刻の足の数 %s" % (INFO["sec"], INFO["dec"], INFO["badrow"], " ".join("%s %d" % (p, len(X[p])) for p in PAIRS)))
_fixkeys = {key(fix_utc(d) + dt.timedelta(minutes=o)) for d in ALLWK for o in (-59, 0, 1, 61)}          # その日の値決め・建て・判定の時刻
dup_fix = sum(k in _fixkeys for p in PAIRS for k in INFO["dup_same"][p])
P("同じ時刻が 2 回出てくる足: 行の文字まで同じ %d か所(使う時刻の全部)、違う %d か所 %s。うち建て・判定・値決めの時刻(その日の F − 59・F・F + 1・F + 61 分)%d か所 %s" % (
    sum(len(v) for v in INFO["dup_same"].values()), len(INFO["dup_diff"]), [x[:2] for x in INFO["dup_diff"][:20]] or "", dup_fix, reg("建て・判定・値決めの足が 2 回出てくる所", 5179, dup_fix)))
reg("2 回出てくる足のうち、値の違う足", 0, len(INFO["dup_diff"]))
BARINFO = {"files": INFO["files"], "header_only_files": INFO["empty"], "unreadable_files": INFO["bad"], "dup_same_all_needed_times": sum(len(v) for v in INFO["dup_same"].values()), "dup_same_entry_exit_fix_times": dup_fix,
           "dup_different": [list(x) for x in INFO["dup_diff"]], "rows_sec_not_00": INFO["sec"], "rows_more_decimals": INFO["dec"], "bad_rows": INFO["badrow"]}

P("\n【1. 暦】")
CAL = {"n_month_end": len(LD), "text_vs_prod_last_bizday_diff": sorted(str(d) for d in set(LD) ^ set(LD_TXT)), "bst_text_vs_prod_diff_days": sum(bst_txt(d) != bst(d) for d in ALLDAY),
       "per_year": {str(y): sum(d.year == y for d in LD) for y in range(2012, 2027)}, "weekday": [sum(d.weekday() == k for d in LD) for k in range(5)], "summer": sum(bst(d) for d in LD), "winter": sum(not bst(d) for d in LD),
       "marks": {k: [str(d) for d in LD if f(d)] for k, f in MARK.items()}}
P("月末の日 %d 日(%s)、年ごと %s" % (len(LD), reg("月末の日", 179, len(LD)), " ".join(str(v) for v in CAL["per_year"].values()))); reg("月末の日の年ごと(2012〜2026)", [12] * 14 + [11], list(CAL["per_year"].values()))
P("曜日 月〜金 %s(%s)。夏・冬 %s(%s)" % (CAL["weekday"], reg("月末の日の曜日(月〜金)", [25, 27, 24, 26, 77], CAL["weekday"]), [CAL["summer"], CAL["winter"]], reg("月末の日の夏・冬", [103, 76], [CAL["summer"], CAL["winter"]])))
P("文面の書き起こしと本番の関数の食い違い: 月末の日 %s / 夏時間 %d 日" % (CAL["text_vs_prod_last_bizday_diff"] or "なし", CAL["bst_text_vs_prod_diff_days"]))
for k, v in CAL["marks"].items(): P("  印: %s %d 日: %s" % (k, len(v), " ".join(v)))
reg("12 月 31 日の月末", ["%d-12-31" % y for y in (2012, 2013, 2014, 2015, 2018, 2019, 2020, 2021, 2024, 2025)], CAL["marks"]["12 月 31 日"])
reg("12 月のほかの月末", ["2016-12-30", "2017-12-29", "2022-12-30", "2023-12-29"], [d for d in CAL["marks"]["12 月"] if d not in CAL["marks"]["12 月 31 日"]])
reg("感謝祭の翌日の月末", ["2013-11-29", "2014-11-28", "2019-11-29", "2024-11-29", "2025-11-28"], CAL["marks"]["感謝祭の翌日"]); reg("英国の休業日の月末の数", 7, len(CAL["marks"]["英国の休業日"]))

P("\n【2. 合図(S&P500)】")
_same = lambda a, b: (a is None and b is None) or (a is not None and b is not None and all(a[k] == b[k] for k in ("ref", "base", "mtd_pct", "up")))
def _full(d):
    try: return L.spx_mtd_state(SPX, d)
    except ValueError: return None
UP = [d for d in LD if sig(d) and sig(d)["up"]]; DOWN = [d for d in LD if sig(d) and not sig(d)["up"]]; FAIL_L = [d for d in LD if sig(d) is None]; POSTD = [d for d in LD if post_on(d)]; PRED = UP + DOWN; PRED.sort()
SIGCHK = {"sha256": SHA, "n_days": len(_cl), "n_missing_close": sum(c is None for c in _cl), "first": str(SD[0]), "last": str(SD[-1]), "sorted_unique": all(a < b for a, b in zip(SD, SD[1:])),
          "text_vs_prod_diff_month_end": [str(d) for d in LD if not _same(sig_txt(d), _full(d))], "window_vs_full_diff_month_end": [str(d) for d in LD if not _same(sig(d), _full(d))],
          "text_vs_prod_diff_all_weekdays": [str(d) for d in ALLWK if not _same(sig_txt(d), sig(d))], "n_fail_month_end": len(FAIL_L), "n_up": len(UP), "n_not_up": len(DOWN), "n_post_signal": len(POSTD),
          "post_signal_per_year": {str(y): sum(d.year == y for d in POSTD) for y in range(2012, 2027)}, "post_signal_days": [str(d) for d in POSTD], "post_first": str(POSTD[0]), "post_last": str(POSTD[-1]),
          "mtd_exactly_zero": [str(d) for d in LD if sig_txt(d) and sig_txt(d)["raw"] == 0], "round_changes_set_month_end": [str(d) for d in LD if (sig_txt(d)["raw"] * 100 > 2.5) != (sig(d)["mtd_pct"] > 2.5)],
          "nearest_to_2.5": sorted(([str(d), sig(d)["mtd_pct"], post_on(d)] for d in LD), key=lambda x: abs(x[1] - 2.5))[:4]}
P("日足 %d 日・終値の欠け %d・範囲 %s〜%s(%s)、昇順で重複なし %s、sha256 %s(%s)" % (SIGCHK["n_days"], SIGCHK["n_missing_close"], SD[0], SD[-1], reg("日足の日数・欠け・範囲", [4267, 0, "2010-01-04", "2026-12-18"], [len(_cl), SIGCHK["n_missing_close"], str(SD[0]), str(SD[-1])]),
    SIGCHK["sorted_unique"], SHA, reg("gspc_daily.json の sha256", "9decb7c5b4d391639ad373aba91b36321573df0f9f3ec59076bbc3369ca38229", SHA)))
P("本番の関数と文面の書き起こしの食い違い: 月末 %s / 月〜金の全部 %s / 範囲を絞って渡した時と全部を渡した時(月末)%s" % (SIGCHK["text_vs_prod_diff_month_end"] or "なし", SIGCHK["text_vs_prod_diff_all_weekdays"] or "なし", SIGCHK["window_vs_full_diff_month_end"] or "なし"))
P("月末: 取得失敗 %d・株高 %d・株高でない %d・直後の合図あり %d(%s)" % (len(FAIL_L), len(UP), len(DOWN), len(POSTD), reg("月末の 取得失敗・株高・株高でない・直後の合図", [0, 124, 55, 66], [len(FAIL_L), len(UP), len(DOWN), len(POSTD)])))
P("  直後の合図の年ごと %s(%s)、最初 %s・最後 %s(%s)" % (" ".join(str(v) for v in SIGCHK["post_signal_per_year"].values()), reg("直後の合図の年ごと", [4, 7, 3, 2, 3, 1, 4, 6, 6, 7, 3, 5, 6, 6, 3], list(SIGCHK["post_signal_per_year"].values())),
    POSTD[0], POSTD[-1], reg("直後の合図の最初・最後", ["2012-01-31", "2026-08-31"], [str(POSTD[0]), str(POSTD[-1])])))
_lo = max((x for x in ((sig(d)["mtd_pct"], str(d)) for d in LD) if x[0] <= 2.5)); _hi = min((x for x in ((sig(d)["mtd_pct"], str(d)) for d in LD) if x[0] > 2.5))
P("  2.5 のすぐ下 %s・すぐ上 %s(%s)。丸め方で変わる月末 %s、ちょうど 0 の月末 %s" % (_lo, _hi, reg("2.5 にいちばん近い月末(下・上)", [[2.43, "2019-07-31"], [2.55, "2025-07-31"]], [list(_lo), list(_hi)]), SIGCHK["round_changes_set_month_end"] or "なし", SIGCHK["mtd_exactly_zero"] or "なし"))

# ---------- 4. 足の有無(暦と足だけ。勝ち負けは見ない) ----------
def make(group, days, variant, pairs=None, side=None):
    oe, ox = VAR[group][variant] if isinstance(variant, str) else variant; out = []
    for d in days:
        if group == "post": out += [leg("post", p, d, POST_SIDE[p], oe, ox) for p in (pairs or PAIRS)]
        elif pre_side(d): out += [leg("pre", p, d, side or pre_side(d), oe, ox) for p in (pairs or ("USDCHF",))]
    return out
DAYS = {"post": POSTD, "pre": PRED}; LEG = {g: {v: make(g, DAYS[g], v) for v in VAR[g]} for g in GROUPS}
nday = lambda rows: len({r[0] for r in rows}); wins = lambda rows: sum(1 for r in rows if r[2])
first = lambda rows: [r for r in rows if r[0] <= HALF]; second = lambda rows: [r for r in rows if r[0] > HALF]
per = lambda rows, i: [r for r in rows if PER3[i][1] <= r[0] <= PER3[i][2]]; no1231 = lambda rows: [r for r in rows if not is1231(r[0])]
P("\n【3. 足の有無(暦と足だけ。ここまで勝ち負けは見ない)】")
BARS = {g: {} for g in GROUPS}
WANT = {("post", "main"): [65, 324, ["2013-03-29 USDJPY", "2026-05-29 *"]], ("post", "delay1"): [65, 324, ["2021-02-26 GBPUSD", "2026-05-29 *"]], ("post", "delay2"): [65, 324, ["2013-03-29 USDCHF", "2026-05-29 *"]], ("post", "ontime"): [65, 325, ["2026-05-29 *"]]}
WANT.update({("pre", v): [174, 174, ["%s USDCHF" % d for d in ("2024-08-30", "2024-12-31", "2026-05-29", "2026-06-30", "2026-07-31")]] for v in ("main", "delay1", "delay2", "ontime")})
for g in GROUPS:
    for v in VAR[g]:
        ok = [r for r in LEG[g][v] if r["ok"]]; ng = [r for r in LEG[g][v] if not r["ok"]]; miss = collections.defaultdict(list)
        for r in ng: miss[str(r["D"])].append(r["p"])
        short = ["%s *" % d if len(ps) == 5 else "%s %s" % (d, " ".join(ps)) for d, ps in sorted(miss.items())]; nd_ = len({r["D"] for r in ok})
        BARS[g][v] = {"units": len(LEG[g][v]), "counted": len(ok), "days": nd_, "per_pair": {p: sum(r["p"] == p for r in ok) for p in (PAIRS if g == "post" else ("USDCHF",))}, "not_counted": ["%s %s(%s)" % (r["D"], r["p"], r["why"]) for r in ng]}
        P("%s %-7s F%+d → F%+d 分: %d 日・%d 本(%s)。無い(* = 5 通貨とも): %s%s" % (GN[g], v, *VAR[g][v], nd_, len(ok), " ".join("%s %d" % kv for kv in BARS[g][v]["per_pair"].items()), "、".join(short) or "なし",
            " → " + reg("%s %s の日数・本数・無い日" % (GN[g], v), WANT[(g, v)], [nd_, len(ok), short]) if (g, v) in WANT else ""))
UNSEEN = {g: [(r["D"], r["p"], False) for r in LEG[g]["main"] if r["ok"]] for g in GROUPS}       # 勝ち負けを伏せた主の一覧(日数と本数だけを数える)
_pre_ok = [r for r in LEG["pre"]["main"] if r["ok"]]
SPLIT = {g: {"前半": [nday(first(u)), len(first(u))], "後半": [nday(second(u)), len(second(u))], "3 つの期間": [[nday(per(u, i)), len(per(u, i))] for i in range(3)], "直近 12 か月の日": sorted({str(r[0]) for r in u if R12[0] <= r[0] <= R12[1]}),
             "12 月 31 日を除く": [nday(no1231(u)), len(no1231(u))], "除いた 12 月 31 日": sorted({str(r[0]) for r in u if is1231(r[0])}), "計算の窓が広がる前・後の日数": [nday([r for r in u if r[0] < WIDE]), nday([r for r in u if r[0] >= WIDE])]} for g, u in UNSEEN.items()}
BARS["split"] = SPLIT; BARS["pre"]["main"].update(up_put=sum(r["side"] == "PUT" for r in _pre_ok), not_up_call=sum(r["side"] == "CALL" for r in _pre_ok))
for g in GROUPS: P("  %s(日数, 本数): %s" % (GN[g], SPLIT[g]))
P("  分け方の日数・本数: %s / %s / %s" % (
    reg("直後 前半・後半・3 つの期間・12/31 を除く・窓の前後", [[42, 209], [23, 115], [[19, 94], [23, 115], [23, 115]], [62, 309], [14, 51]], [SPLIT["post"][k] for k in ("前半", "後半", "3 つの期間", "12 月 31 日を除く", "計算の窓が広がる前・後の日数")]),
    reg("直前 前半・後半・3 つの期間・12/31 を除く・窓の前後", [[119, 119], [55, 55], [[59, 59], [60, 60], [55, 55]], [165, 165], [37, 137]], [SPLIT["pre"][k] for k in ("前半", "後半", "3 つの期間", "12 月 31 日を除く", "計算の窓が広がる前・後の日数")]),
    reg("直前 株高の PUT・株高でない CALL の日数", [122, 52], [BARS["pre"]["main"]["up_put"], BARS["pre"]["main"]["not_up_call"]])))
reg("直近 12 か月の日(直後)と日数(直前)", [["2026-04-30", "2026-08-31"], 9], [SPLIT["post"]["直近 12 か月の日"], len(SPLIT["pre"]["直近 12 か月の日"])]); reg("直後で除く 12 月 31 日", ["2019-12-31", "2020-12-31", "2021-12-31"], SPLIT["post"]["除いた 12 月 31 日"])
UPLE = [d for d in UP if not post_on(d)]; OUT1, OUT2 = make("post", UPLE, "main"), make("post", DOWN, "main"); P3L = make("pre", UP, "main", pairs=PRE3, side="CALL")
cnt_ = lambda legs: [len({r["D"] for r in legs if r["ok"]}), sum(r["ok"] for r in legs)]
P("  合図の外: 株高だが 2.5%% 以下 %d 日(足のある %s)・株高でない %d 日(足のある %s)(%s)。直前の 3 通貨 %s(%s)" % (len(UPLE), cnt_(OUT1), len(DOWN), cnt_(OUT2),
    reg("(vii) 株高だが 2.5% 以下・株高でない の日数と足のある日・本数", [58, [56, 280], 55, [51, 254]], [len(UPLE), cnt_(OUT1), len(DOWN), cnt_(OUT2)]), cnt_(P3L), reg("(viii) 直前 3 通貨の日数・本数", [122, 366], cnt_(P3L))))
# --- 比べる相手(月末でない月〜金) ---
CMP_OK = [d for d in CMP if sig(d) is not None]; CMP_NG = [d for d in CMP if sig(d) is None]; CPOSTD = [d for d in CMP_OK if post_on(d)]
CPOST_RAW = [d for d in CMP_OK if sig(d)["up"] and sig_txt(d)["raw"] * 100 > 2.5]               # 丸めない読み方(並べるだけ)
CDAYS = {"post": CPOSTD, "pre": CMP_OK}; CL = {g: make(g, CDAYS[g], "main") for g in GROUPS}; CU = {g: [(r["D"], r["p"], False) for r in CL[g] if r["ok"]] for g in GROUPS}
_cs = [r["side"] for r in CL["pre"] if r["ok"]]; _exc = lambda g: nday([r for r in CU[g] if r[0] not in PRE3D])
_ng_odd = [str(d) for d in CMP_NG if bisect.bisect_left(SD, d) > bisect.bisect_left(SD, dt.date(d.year, d.month, 1))]        # その月の米国の取引日がもうあるのに読めない日
CMPINFO = {"weekdays": len(CMP), "signal_fail": len(CMP_NG), "signal_fail_day_of_month": sorted({d.day for d in CMP_NG}), "signal_fail_other_reason": _ng_odd, "readable": len(CMP_OK), "post_signal_days": len(CPOSTD), "post_days_legs": [nday(CU["post"]), len(CU["post"])],
           "post_halves_days": [nday(first(CU["post"])), nday(second(CU["post"]))], "post_round_diff_days": sorted(str(d) for d in set(CPOST_RAW) ^ set(CPOSTD)), "post_signal_days_unrounded": len(CPOST_RAW),
           "pre_days": nday(CU["pre"]), "pre_up_notup": [_cs.count("PUT"), _cs.count("CALL")], "pre_halves_days": [nday(first(CU["pre"])), nday(second(CU["pre"]))], "days_excl_3_before_month_end": [_exc("post"), _exc("pre")]}
P("月末でない月〜金 %d 日(%s〜%s)、読めない %d 日(月の %s 日。その月の取引日がもうあるのに読めない日 %s)、読める %d 日(%s)" % (len(CMP), CMP[0], CMP[-1], len(CMP_NG), CMPINFO["signal_fail_day_of_month"], _ng_odd or "なし", len(CMP_OK), reg("比べる相手の日数・読めない日・読める日", [3712, 200, 3512], [len(CMP), len(CMP_NG), len(CMP_OK)])))
P("  直後の形: 合図あり %d 日、足のある日・本数 %s、前半・後半 %s 日(%s)" % (len(CPOSTD), CMPINFO["post_days_legs"], CMPINFO["post_halves_days"], reg("比べる相手 直後: 合図の日・足のある日と本数・前半と後半", [793, [770, 3850], [535, 235]], [len(CPOSTD), CMPINFO["post_days_legs"], CMPINFO["post_halves_days"]])))
P("  丸めない読み方なら %d 日、変わる日 %s(%s)" % (len(CPOST_RAW), CMPINFO["post_round_diff_days"], reg("丸めない読み方の日数と変わる日", [797, ["2012-01-16", "2012-01-17", "2013-01-08", "2026-08-26"]], [len(CPOST_RAW), CMPINFO["post_round_diff_days"]])))
P("  直前 USDCHF: 足のある %d 日、株高・株高でない %s、前半・後半 %s(%s)" % (CMPINFO["pre_days"], CMPINFO["pre_up_notup"], CMPINFO["pre_halves_days"], reg("比べる相手 直前: 足のある日・株高と株高でない・前半と後半", [3395, [2183, 1212], [2324, 1071]], [CMPINFO["pre_days"], CMPINFO["pre_up_notup"], CMPINFO["pre_halves_days"]])))
P("  月末の前の 3 日を除く: 直後・直前 %s 日(%s)" % (CMPINFO["days_excl_3_before_month_end"], reg("月末の前の 3 日を除いた日数(直後・直前)", [587, 2876], CMPINFO["days_excl_3_before_month_end"])))
# --- にせの時刻(30 通り。主と同じ日の集合・同じ合図・同じ向き) ---
PLL = {g: {t: make(g, DAYS[g], (t, t + 60)) for t in FAKE_PRE + FAKE_POST} for g in GROUPS}
_rng = lambda g, ts: [min(cnt_(PLL[g][t])[0] for t in ts), max(cnt_(PLL[g][t])[0] for t in ts), min(cnt_(PLL[g][t])[1] for t in ts), max(cnt_(PLL[g][t])[1] for t in ts)]
PLINFO = {g: {"前": _rng(g, FAKE_PRE), "後": _rng(g, FAKE_POST)} for g in GROUPS}
P("にせの時刻の足(日数の最小・最大、本数の最小・最大): %s(%s)" % (PLINFO, reg("にせの時刻の足の有無", {"post": {"前": [65, 65, 322, 325], "後": [62, 65, 304, 323]}, "pre": {"前": [173, 174, 173, 174], "後": [164, 170, 164, 170]}}, PLINFO)))
# --- 売り買いの幅(幅だけを見た点検。(x) の材料) ---
def med(v): v = sorted(v); n = len(v); return None if not n else (v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2)
SPREAD = {}
for g in GROUPS:
    o = [r for r in LEG[g]["main"] if r["ok"]]; SPREAD[g] = {"n": len(o)}
    for nm, c in (("建て", "e"), ("判定", "x")):
        v = [((r[c][1] - r[c][0]) / 10, str(r["D"]), r["p"]) for r in o]; mx = max(v)
        SPREAD[g][nm] = {"median_pip": med([a[0] for a in v]), "max_pip": mx[0], "max_at": "%s %s" % mx[1:], "bid_ge_ask": sum(a[0] <= 0 for a in v), "per_pair_median_max": {p: [med([a[0] for a in v if a[2] == p]), max(a[0] for a in v if a[2] == p)] for p in PAIRS if any(a[2] == p for a in v)}}
_pm = [x for nm in ("建て", "判定") for x in SPREAD["post"][nm]["per_pair_median_max"].values()]
_sh = {p: [q[0] >= q[1] for q in (X[p].get(key(fix_utc(d) + dt.timedelta(minutes=1))) for d in LD) if q] for p in PAIRS}; _shp = {p: round(100 * sum(v) / len(v), 1) for p, v in _sh.items()}
P("売り買いの幅(合図ありの月末の建てと判定の足、通貨ごと): 中央値 %s〜%s pip・最大 %s pip(%s)。月末の F + 1 分の足で買値 ≥ 売値の割合 %s%%(%s)" % (min(x[0] for x in _pm), max(x[0] for x in _pm), max(x[1] for x in _pm),
    reg("合図ありの月末の幅(中央値の幅・最大)", [0.2, 0.4, 2.9], [min(x[0] for x in _pm), max(x[0] for x in _pm), max(x[1] for x in _pm)]), _shp, reg("月末の建ての足で買値 ≥ 売値の割合(通貨の最小・最大、%)", [6, 16], [round(min(_shp.values())), round(max(_shp.values()))])))
# --- 門(前向き)で最初に数える 3 回の日付。読み取りはまだ無い ---
GATE = {"state": "まだ(読みの記録なし)", "days": [str(L.london_last_bizday(2027, m)) for m in (1, 2, 3)], "summer_time": [L.london_bst(L.london_last_bizday(2027, m)) for m in (1, 2, 3)]}
P("門で最初に数える 3 回: %s(%s)。読みの記録はまだ無いので、門は付けられない" % (" ".join(GATE["days"]), reg("門で最初に数える 3 日(3 回目だけ夏時間)", [["2027-01-29", "2027-02-26", "2027-03-31"], [False, False, True]], [GATE["days"], GATE["summer_time"]])))
# --- 暦の表(下書きの 2 人が合わせた表)との突き合わせ。自分の暦を先に作ってから比べる ---
CALCMP = None
if DAYSCSV and os.path.exists(DAYSCSV):
    with open(DAYSCSV, encoding="utf-8-sig", newline="") as f: tab = list(csv.DictReader(f))
    diffs = []; tl = {r["ldn"] for r in tab}; ml = {str(d) for d in LD}; nchk = 0; used = set()
    diffs += ["%s: 表にだけある" % x for x in sorted(tl - ml)] + ["%s: 自分の暦にだけある" % x for x in sorted(ml - tl)]
    has = lambda p, d, oe, ox: str(int(leg("x", p, d, "CALL", oe, ox)["ok"]))
    COLS = [("%s_post_%s" % (p, s), p, a, b) for p in PAIRS for s, a, b in (("deriv", 1, 61), ("late", 2, 62), ("to", 0, 60))] + [("USDCHF_pre_deriv", "USDCHF", -59, 1), ("USDCHF_pre_late", "USDCHF", -58, 2), ("USDCHF_pre_to", "USDCHF", -60, 0), ("USDCHF_pre_exp1600", "USDCHF", -59, 0)]
    COLS += [("%s_pre_%s" % (p, s), p, a, b) for p in PRE3 for s, a, b in (("deriv", -59, 1), ("to", -60, 0))]
    for r in tab:
        d = dt.date.fromisoformat(r["ldn"])
        if d not in LSET: continue
        s = sig(d); kinds = set(filter(None, re.split(r"\|", r["flags"])))
        mine = {"wd": WDJ[d.weekday()], "bst": str(int(bst(d))), "fix_utc": "%02d:00" % fix_utc(d).hour, "ref": s["ref"], "base": s["base"], "up": str(int(s["up"])), "post": str(int(post_on(d)))}
        mine.update({c: has(p, d, a, b) for c, p, a, b in COLS}); used |= set(mine) | {"ldn", "mtd_pct", "flags"}
        for k, v in mine.items():
            nchk += 1
            if r.get(k) != v: diffs.append("%s %s: 表 %s / 自分 %s" % (r["ldn"], k, r.get(k), v))
        want = {"mtd_pct": abs(float(r["mtd_pct"]) - s["mtd_pct"]) < 1e-9, "印 英国の休業日": (d in UK_HOL) == any(x.startswith("UK:") for x in kinds), "印 聖金曜日": (d in GOODFRI) == ("GoodFriday" in kinds),
                "印 12 月": (("Dec%d" % d.day) in kinds) if d.month == 12 else not any(x.startswith("Dec") for x in kinds), "印 感謝祭の翌日": MARK["感謝祭の翌日"](d) == ("US:day after Thanksgiving" in kinds)}
        nchk += len(want); diffs += ["%s %s: 表 %s・%s / 自分 %s" % (r["ldn"], k, r["mtd_pct"], r["flags"], s["mtd_pct"]) for k, ok in want.items() if not ok]
    CALCMP = {"file": os.path.basename(DAYSCSV), "table_rows": len(tab), "my_days": len(LD), "cells_compared": nchk, "columns_in_table": len(tab[0]), "columns_not_compared": sorted(set(tab[0]) - used), "differences": diffs}
    P("暦の表 %s: 表 %d 行・自分の暦 %d 日、比べた欄 %d 個(表の %d 列のうち比べていない列 %s)、食い違い %d 個%s" % (CALCMP["file"], len(tab), len(LD), nchk, len(tab[0]), CALCMP["columns_not_compared"] or "なし", len(diffs), (": " + " / ".join(diffs[:40])) if diffs else ""))
REGBAD = [r for r in REG if not r["same"]]
P("⇒ 登録の文面の数との突き合わせ(勝ち負けを見る前): %d 件のうち一致 %d 件・違う %d 件%s" % (len(REG), len(REG) - len(REGBAD), len(REGBAD), "".join("\n   違う: %s 登録 %s / 自分 %s" % (r["item"], r["registered"], r["got"]) for r in REGBAD)))

# ---------- 5. 数え方の道具 ----------
def summ(rows):
    n = len(rows); w = wins(rows); ds = sorted({r[0] for r in rows})
    return {"n": n, "wins": w, "rate": (w / n if n else None), "days": len(ds), "first": str(ds[0]) if ds else None, "last": str(ds[-1]) if ds else None}
def dayz(rows, be):
    """日単位の z: 日ごとの 勝ち ÷ 本数 の平均 m・標本の標準偏差 sd(n − 1)・日数 n から (m − 分岐) ÷ (sd ÷ √n)。"""
    by = collections.defaultdict(list)
    for D, p, w in rows: by[D].append(w)
    v = [sum(x) / len(x) for x in by.values()]; n = len(v)
    if n < 2: return {"n": n, "m": (v[0] if v else None), "sd": None, "z": None}
    m = sum(v) / n; sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1)); return {"n": n, "m": m, "sd": sd, "z": ((m - be) / (sd / math.sqrt(n)) if sd > 0 else None)}
def repl_day(rows, reverse=False, k=2):
    """直後の群: 勝ち(逆の置き換えは負け)の本数が多い日から 2 日(同じ本数なら新しい日から)の全部の本を負け(逆は勝ち)にする。"""
    by = collections.Counter()
    for D, p, w in rows: by[D] += int(w != reverse)
    ds = [D for D in sorted(by, key=lambda D: (-by[D], -D.toordinal())) if by[D] > 0][:k]
    return [(D, p, (reverse if D in ds else w)) for D, p, w in rows], [str(D) for D in ds]
def repl_leg(rows, reverse=False, k=2):
    """直前の群と、直後の通貨ごと: 新しい勝ち(逆の置き換えは負け)から 2 本を負け(逆は勝ち)にする。1 日 1 本の集合にだけ使う。"""
    ix = sorted((i for i, r in enumerate(rows) if r[2] != reverse), key=lambda i: -rows[i][0].toordinal())[:k]
    return [(D, p, (reverse if i in ix else w)) for i, (D, p, w) in enumerate(rows)], [str(rows[i][0]) for i in ix]
ge = lambda w, n, line: n > 0 and w * 10000 >= n * line                    # 割合は丸めずに整数で比べる
fr = lambda rows: Fraction(wins(rows), len(rows))
def part(name, rows, test, repl, test31=None, extra=None):
    """条件の 1 つの部分。同じ test を、そのまま・置き換えの後・逆の置き換えの後・12/31 を除いた後に当てる(にせの時刻だけ、12/31 を除いた線 test31 に替える)。extra = 数え直しごとに並べて出す数字。"""
    a, ua = repl(rows); b, ub = repl(rows, True); x = no1231(rows); sets = {"": rows, "repl_": a, "rev_": b, "x1231_": x}
    o = {"name": name, "n": len(rows), "wins": wins(rows), "rate": wins(rows) / len(rows), "met": test(rows), "repl_wins": wins(a), "repl_units": ua, "met_repl": test(a), "rev_wins": wins(b), "rev_units": ub, "met_rev": test(b),
         "x1231_n": len(x), "x1231_wins": wins(x), "x1231_rate": wins(x) / len(x), "met_x1231": (test31 or test)(x)}
    for k, f in (extra or {}).items(): o.update({pre + k: f(s) for pre, s in sets.items()})
    return o
def line_part(name, rows, line, repl): o = part(name, rows, lambda r: ge(wins(r), len(r), line), repl); o.update(line=line / 10000, need_wins=-(-len(rows) * line // 10000)); return o
def status(parts, use_x=True):
    """満たす / ぎりぎり(置き換えか 12/31 を除くと外れる)/ 外した(僅差で外した = 逆の置き換えなら満たす)。"""
    if not all(p["met"] for p in parts): return "外した(僅差で外した)" if all(p["met_rev"] for p in parts) else "外した"
    return "満たす" if all(p["met_repl"] and (p["met_x1231"] or not use_x) for p in parts) else "ぎりぎり"
def why(parts, use_x=True):
    return [p["name"] + "".join(("(置き換えで外れる)" if not p["met_repl"] else "", "(12 月 31 日を除くと外れる)" if use_x and not p["met_x1231"] else "")) for p in parts if not p["met_repl"] or (use_x and not p["met_x1231"])]

# ---------- 6. 土台の再現(合否を付ける前に確かめる) ----------
P("\n【4. 土台の再現(合否の前)】")
PF = {"computed": False}; RECON = None; ENV = {}; SIX = ("EU00", "EU02", "EU05", "GB00", "GB02", "GB05"); ME3 = ("月末の直前 3", "月末 USDCHF", "月末の直後")
REC185 = {("決まり込み", "前半"): 8.25, ("決まり込み", "後半"): 10.19, ("決まりなし", "前半"): 6.53, ("決まりなし", "後半"): 8.23}
def meas(days, x):
    """期間ごとに 0 から積み直した 年の利益 ÷ 最大の落ち込み と、落ち込みの始まり・底の日、暦年ごとの最大の落ち込み(金額は外に出さない。比だけに使う)。"""
    yr = np.array([int(k[:4]) for k in days]); da = np.array(days); out = {}; dd_ = lambda v: np.maximum.accumulate(np.maximum(np.cumsum(v), 0)) - np.cumsum(v)
    for nm, m in (("前半", yr < 2020), ("後半", yr >= 2020), ("15 年", np.ones(len(days), bool))):
        xs, ds = x[m], da[m]; ddv = dd_(xs); i = int(np.argmax(ddv)); c = np.cumsum(xs); j = int(np.argmax(c[:i + 1])); span = (dt.date.fromisoformat(str(ds[-1])) - dt.date.fromisoformat(str(ds[0]))).days / 365.25
        out[nm] = {"py": float(xs.sum()) / span, "dd": float(ddv[i]), "ratio": float(xs.sum()) / span / float(ddv[i]), "dd_from": str(ds[j]) if c[j] > 0 else "始まり(0)", "dd_to": str(ds[i])}
    out["年"] = {int(y): float(dd_(x[yr == y]).max()) for y in sorted(set(yr.tolist()))}; return out
try:
    import numpy as np
    q185 = os.path.join(RES, "q185_v161_leg_by_leg.py"); src = open(q185, encoding="utf-8").read(); ENV = {"__file__": q185, "__name__": "q185_part"}
    keep = sys.argv; sys.argv = ["q185", F1, F0, QCACHE, GSPC, GSPC, OPS]              # 文面どおりの引数で、先頭から「== 群ごと」の行の手前までと with_rule の定義をそのまま実行する
    try:
        with contextlib.redirect_stdout(io.StringIO()): exec(src[:src.index('print("== 群ごと')], ENV)
    finally: sys.argv = keep
    exec(src[src.index("def with_rule"):src.index("def rep(")], ENV)
    COL, G, SC = ENV["C"], ENV["G"], ENV["SC"]; FORM = [c for c in G if c in ENV["BASE"] or c.replace("候補 ", "") in SIX]        # (a) v1.61 = 6 本とも
    days0 = list(ENV["days"]); w0 = np.array([1.0 if c in FORM else 0.0 for c in G]); m0 = {"決まり込み": meas(days0, ENV["with_rule"](w0)), "決まりなし": meas(days0, ENV["M"] @ w0)}
    got = {k: m0[k[0]][k[1]]["ratio"] for k in REC185}; repro = all(round(got[k], 2) == REC185[k] for k in REC185)
    PF.update(base_repro={"%s・%s" % k: {"got": got[k], "record": REC185[k], "same_to_2dp": round(got[k], 2) == REC185[k]} for k in REC185}, base_repro_ok=repro, base_axis={"days": len(days0), "first": days0[0], "last": days0[-1]}, form_columns=FORM)
    P("(p) の土台 = q185 の「(a) v1.61 = 6 本とも」: 年の利益 ÷ 最大の落ち込み %s [記録 %s] → %s(軸 %d 日、%s〜%s)" % (" / ".join("%s・%s %.4f" % (*k, got[k]) for k in REC185), " / ".join("%.2f" % v for v in REC185.values()), "小数 2 桁まで合う" if repro else "合わない → 比べない", len(days0), days0[0], days0[-1]))
except Exception as ex: repro = False; PF["error"] = repr(ex); P("(p) の土台を作れない: %r" % ex); traceback.print_exc(file=sys.stdout)
REPRO = {}
for nm, g, pairs, want, tol in (("直後 4 通貨", "post", PAIRS[:4], (195, 256), 3), ("直後 USDJPY", "post", ("USDJPY",), (49, 64), 2), ("直前 USDCHF", "pre", ("USDCHF",), (109, 169), 2)):
    s = summ([r for r in T(LEG[g]["ontime"]) if r[0] <= Q125_END and r[1] in pairs]); REPRO[nm] = dict(s, registered_wins=want[0], registered_n=want[1], diff_wins=s["wins"] - want[0], tolerance=tol, within=abs(s["wins"] - want[0]) <= tol)
    P("(iv) %s 定刻(L 〜%s): %d / %d 本(%d 日)= %.2f%% | 追補251 の率から逆に読んだ数 %d / %d | 勝ちの差 %+d 本(許す幅 %d 本)→ %s" % (nm, Q125_END, s["wins"], s["n"], s["days"], 100 * s["rate"], *want, REPRO[nm]["diff_wins"], tol, "幅の内" if REPRO[nm]["within"] else "幅を超えた"))
if ENV.get("at"):                                                                      # q125 の関数をそのまま使って数えた月末の脚(足が無い時は 2 分後まで探す・丸めてから比べる・合図は丸めない・古さの決まりなし)
    E_ = ENV; Q = {}
    for d in (x for x in LD if x <= Q125_END):
        prev = [x for x in E_["sd_"] if x < d and (x.year, x.month) == (d.year, d.month)]; pm = [x for x in E_["sd_"] if x < dt.date(d.year, d.month, 1)]
        if not (prev and pm): continue
        xq = E_["spx"][prev[-1]] / E_["spx"][pm[-1]] - 1; fx = E_["fixt"](d); H = dt.timedelta(hours=1)
        for p in PAIRS:
            b, c, e = E_["at"](p, fx - H), E_["at"](p, fx), E_["at"](p, fx + H)
            if c and e and xq > 0.025: Q[("post", d, p)] = bool((E_["lo"] if POST_SIDE[p] == "PUT" else E_["hi"])(p, c, e))
            if p == "USDCHF" and b and c and xq != 0: Q[("pre", d, p)] = bool((E_["lo"] if xq > 0 else E_["hi"])(p, b, c))
    RECON = {}
    for nm, g, pairs in (("直後 4 通貨", "post", PAIRS[:4]), ("直後 USDJPY", "post", ("USDJPY",)), ("直前 USDCHF", "pre", ("USDCHF",))):
        qd = {k[1:]: w for k, w in Q.items() if k[0] == g and k[2] in pairs}; md = {(r[0], r[1]): r[2] for r in T(LEG[g]["ontime"]) if r[0] <= Q125_END and r[1] in pairs}
        RECON[nm] = {"q125_style": [sum(qd.values()), len(qd)], "this_row": [sum(md.values()), len(md)], "only_in_q125_style": sorted("%s %s" % k for k in qd.keys() - md.keys()), "only_in_this_row": sorted("%s %s" % k for k in md.keys() - qd.keys()), "different_result": sorted("%s %s" % k for k in qd.keys() & md.keys() if qd[k] != md[k])}
        P("     %s: q125 の関数で数え直した勝ち・本数 %s、この行の定刻 %s。片方にだけある本 %s、勝ち負けが違う本 %s" % (nm, RECON[nm]["q125_style"], RECON[nm]["this_row"], RECON[nm]["only_in_q125_style"] + RECON[nm]["only_in_this_row"] or "なし", RECON[nm]["different_result"] or "なし"))
if not all(r["within"] for r in REPRO.values()): P("★ 許す幅を超えた。上の一覧の理由を台帳に書いてから合否を付ける")

# ---------- 7. 主の数字と基準 (a)〜(g)・(r)、結果の割り当て ----------
M_ = {g: T(LEG[g]["main"]) for g in GROUPS}; CM = {g: T(CL[g]) for g in GROUPS}; PL = {g: {t: T(PLL[g][t]) for t in PLL[g]} for g in GROUPS}; MAINS = {g: summ(M_[g]) for g in GROUPS}
SIDE = {s: T([r for r in LEG["pre"]["main"] if r["side"] == s]) for s in ("PUT", "CALL")}
def f_stats(main_rows, pl, sel=lambda r: r):
    nd = nday(sel(main_rows)); floor = math.sqrt(0.25 / nd); o = {"main_days": nd, "floor": floor}; allr = []
    for side, ts in (("前", FAKE_PRE), ("後", FAKE_POST)):
        v = [wins(sel(pl[t])) / len(sel(pl[t])) for t in ts]; m = sum(v) / len(v); sd = math.sqrt(sum((a - m) ** 2 for a in v) / (len(v) - 1)); allr += v
        o[side] = {"mean": m, "sd": sd, "spread": max(sd, floor), "line": m + 3 * max(sd, floor), "min": min(v), "max": max(v)}
    o["max30"] = max(allr); return o
def f_ok(o): return lambda rows: (lambda r: r >= o["前"]["line"] and r >= o["後"]["line"] and r > o["max30"])(wins(rows) / len(rows))
def evaluate(g, be, ps):
    repl = repl_day if g == "post" else repl_leg; m = M_[g]; adv, d1, d2 = T(LEG[g]["main"], "w05"), T(LEG[g]["delay1"]), T(LEG[g]["delay2"]); c = CM[g]; Z = lambda rows: dayz(rows, be / 10000)
    C = {"a": [line_part("全体", m, ps, repl), line_part("前半(〜2021-11-30)", first(m), ps, repl), line_part("後半(2021-12-01〜)", second(m), ps, repl)],
         "b": [line_part("0.5 pip 不利", adv, be, repl), line_part("1 分遅れ", d1, be, repl)],
         "c": [part("日単位の z", m, lambda r: Z(r)["z"] >= 2.5, repl, extra={"z": lambda r: Z(r)["z"], "days": lambda r: Z(r)["n"], "day_mean": lambda r: Z(r)["m"], "day_sd": lambda r: Z(r)["sd"]})],
         "d": [line_part(PER3[i][0], per(m, i), be, repl) for i in range(3)], "e": [], "f": []}
    for nm, sel, test in (("全体(5.0pt 以上)", lambda r: r, lambda f: f >= Fraction(5, 100)), ("前半(差がプラス)", first, lambda f: f > 0), ("後半(差がプラス)", second, lambda f: f > 0)):
        q = fr(sel(c)); o = part(nm, sel(m), lambda r, q=q, test=test: test(fr(r) - q), repl, extra={"diff_pt": lambda r, q=q: float(100 * (fr(r) - q))}); o.update(cmp_n=len(sel(c)), cmp_wins=wins(sel(c)), cmp_rate=float(q), cmp_days=nday(sel(c))); C["e"].append(o)
    st0, st1 = f_stats(m, PL[g]), f_stats(m, PL[g], no1231); o = part("にせの時刻", m, f_ok(st0), repl, test31=f_ok(st1)); r = o["rate"]
    o.update(stats=st0, x1231_stats=st1, met_before=r >= st0["前"]["line"], met_after=r >= st0["後"]["line"], met_above_all30=r > st0["max30"], need_wins=next((w for w in range(len(m) + 1) if f_ok(st0)([(None, None, i < w) for i in range(len(m))])), None)); C["f"].append(o)
    C["g"] = [line_part(p, [r for r in m if r[1] == p], be, repl_leg) for p in PAIRS] if g == "post" else [line_part("株高の月の PUT", SIDE["PUT"], be, repl_leg), line_part("株高でない月の CALL", SIDE["CALL"], be, repl_leg)]
    st = {k: status(v) for k, v in C.items()}; z = C["c"][0]["z"]; miss = [k for k in "abcdefg" if st[k].startswith("外した")]; edge = [k for k in "abcdefg" if st[k] == "ぎりぎり"]; J = lambda ks: "・".join("(%s)" % k for k in ks)
    # 結果の割り当て(文面の順)
    if "a" in miss or "e" in miss: label, reason = "不合格", "%s を外した((a) か (e) を外すと、そこで打ち切り)" % J(miss)
    elif not miss and edge: label, reason = "惜しい", "(a)〜(g) を全部満たすが、%s がぎりぎり" % J(edge)
    elif not miss: label, reason = "門待ち", "(a)〜(g) をぎりぎりでなく全部満たし、門がまだ終わっていない"
    elif miss == ["c"] and 2.0 <= z < 2.5 and not edge: label, reason = "惜しい", "外したのは「z が 2.0 以上 2.5 未満」だけ"
    elif miss == ["g"] and not edge: label, reason = "惜しい", "外したのは (g) だけ"
    else: label, reason = "不合格", "「惜しい」に当たらない外れ方(外した %s%s)" % (J(miss), "、ぎりぎり %s" % J(edge) if edge else "")
    out = {"breakeven": be / 10000, "pass_line": ps / 10000, "conditions": C, "status": st, "border_reasons": {k: why(C[k]) for k in edge}, "z": z, "missed": miss, "borderline": edge, "label": label, "reason": reason,
           "c_strong_note": bool(z >= 3.0 and all(ge(wins(per(m, i)), len(per(m, i)), ps) for i in range(3)))}
    if g == "post":
        R = [line_part("1 分遅れ 全体(合格線)", d1, ps, repl), line_part("1 分遅れ 前半(分岐)", first(d1), be, repl), line_part("1 分遅れ 後半(分岐)", second(d1), be, repl), line_part("2 分遅れ 全体(分岐)", d2, be, repl)]
        out["r"] = {"parts": R, "status": status(R, use_x=False), "status_if_1231_also_excluded": status(R)}
    return out
EV = {g: {nm: evaluate(g, be, ps) for nm, be, ps, _ in LINES} for g in GROUPS}
yn = lambda b: "○" if b else "×"
def show(p):
    tail = "置き換え後 %d 勝(%s)" % (p["repl_wins"], " ".join(p["repl_units"])); x31 = "12/31 を除く %d / %d" % (p["x1231_wins"], p["x1231_n"])
    if "z" in p: return "    %s = %.3f(%d 日、日ごとの率の平均 %.4f・標準偏差 %.4f)%s | %s z %.3f %s | %s z %.3f(%d 日)%s | 逆の置き換え z %.3f %s" % (p["name"], p["z"], p["days"], p["day_mean"], p["day_sd"], yn(p["met"]), tail, p["repl_z"], yn(p["met_repl"]), x31, p["x1231_z"], p["x1231_days"], yn(p["met_x1231"]), p["rev_z"], yn(p["met_rev"]))
    if "stats" in p:
        s, t = p["stats"], p["x1231_stats"]; f = lambda o: " / ".join("%s: 平均 %.3f%%・標準偏差 %.3fpt・ぶれ %.3fpt → 線 %.3f%%" % (k, 100 * o[k]["mean"], 100 * o[k]["sd"], 100 * o[k]["spread"], 100 * o[k]["line"]) for k in ("前", "後")) + " / 30 通りの最大 %.3f%%(ぶれの下限 %.4f)" % (100 * o["max30"], o["floor"])
        return "    主 %d / %d = %.3f%%。%s。前の線 %s・後の線 %s・30 通りより上 %s(要る勝ち %s 本)%s | %s = %.3f%% %s | 逆の置き換え %d 勝 %s\n      %s = %.3f%%。%s → %s" % (p["wins"], p["n"], 100 * p["rate"], f(s), yn(p["met_before"]), yn(p["met_after"]), yn(p["met_above_all30"]), p["need_wins"], yn(p["met"]),
            tail, 100 * p["repl_wins"] / p["n"], yn(p["met_repl"]), p["rev_wins"], yn(p["met_rev"]), x31, 100 * p["x1231_rate"], f(t), yn(p["met_x1231"]))
    if "cmp_n" in p: return "    %s: %d / %d = %.3f%% − 相手 %d / %d = %.3f%%(%d 日)= %+.3fpt %s | %s %+.3fpt %s | %s %+.3fpt %s | 逆の置き換え %+.3fpt %s" % (p["name"], p["wins"], p["n"], 100 * p["rate"], p["cmp_wins"], p["cmp_n"], 100 * p["cmp_rate"], p["cmp_days"], p["diff_pt"], yn(p["met"]), tail, p["repl_diff_pt"], yn(p["met_repl"]), x31, p["x1231_diff_pt"], yn(p["met_x1231"]), p["rev_diff_pt"], yn(p["met_rev"]))
    return "    %s: %d / %d = %.3f%%(線 %.2f%%、要る勝ち %d 本)%s | %s = %.3f%% %s | %s = %.3f%% %s | 逆の置き換え %d 勝 %s" % (p["name"], p["wins"], p["n"], 100 * p["rate"], 100 * p["line"], p["need_wins"], yn(p["met"]), tail, 100 * p["repl_wins"] / p["n"], yn(p["met_repl"]), x31, 100 * p["x1231_rate"], yn(p["met_x1231"]), p["rev_wins"], yn(p["met_rev"]))
CN = {"a": "全体・前半・後半が合格線以上", "b": "全体で、0.5 pip 不利・1 分遅れがそれぞれ分岐以上", "c": "日単位の z(分岐との差)が 2.5 以上", "d": "3 つの期間のそれぞれが分岐以上", "e": "月末でない日の同じ形より全体で 5.0pt 以上高く、前半・後半とも差がプラス", "f": "にせの時刻", "g": "通貨ごと(直後)/ 向きごと(直前)が分岐以上"}
P("\n【5. 主の数字と基準】(主 = 中値・1 分後の建て・同値は負け・本数こみの率。確かめ直しの条件 = (a)(c)(d)(e)(g)、まだ見ていない条件 = (b)(f)(p)(r)・門。新しい根拠は後者だけ)")
for g in GROUPS:
    s = MAINS[g]; P("\n■ %s: 主 %d / %d = %.3f%%(%d 日、%s〜%s)" % (GL[g], s["wins"], s["n"], 100 * s["rate"], s["days"], s["first"], s["last"]))
    for nm, be, ps, _ in LINES:
        e = EV[g][nm]; P("  ―― %s(分岐 %.2f%%・合格線 %.2f%%)――" % (nm, be / 100, ps / 100))
        for k in "abcdefg":
            P("  (%s) %s → %s%s" % (k, CN[k], e["status"][k], "(%s)" % "、".join(e["border_reasons"][k]) if k in e["border_reasons"] else ""))
            for p in e["conditions"][k]: P(show(p))
        if e["c_strong_note"]: P("  (c) の書き添え: z が 3.0 以上で、3 つの期間が全部合格線以上 =「強い」")
        P("  ⇒ 結果(%s): %s — %s" % (nm, e["label"], e["reason"]))
        if g == "post":
            P("  (r) 受け皿(1 分遅れ 全体が合格線以上・前半と後半が分岐以上、2 分遅れ 全体が分岐以上)→ %s(12/31 の数え直しは文面では (a)〜(g) だけ。(r) にも当てる読み方なら %s)" % (e["r"]["status"], e["r"]["status_if_1231_also_excluded"]))
            for p in e["r"]["parts"]: P(show(p))
SREAD = {g: 0.5 + 0.4 * (MAINS[g]["rate"] - 0.5) for g in GROUPS}
P("\n(s) 割り引いた読み 0.5 + 0.4 ×(主の全体の率 − 0.5): 直後 %.3f%%・直前 %.3f%%(合否にも提案の可否にも使わない)" % (100 * SREAD["post"], 100 * SREAD["pre"]))

# ---------- 8. 並べる数字(合否に使わない。後から選ぶ材料にしない) ----------
P("\n【6. 並べる数字(合否に使わない。後から選ぶ材料にしない)】")
DISP = collections.OrderedDict()
def row(sec, label, rows):
    s = summ(rows)
    for nm, be, _, _ in LINES: s["z_" + nm] = dayz(rows, be / 10000)["z"] if s["days"] >= 2 else None
    DISP.setdefault(sec, collections.OrderedDict())[label] = s; f = lambda v: "-" if v is None else "%.2f" % v
    P("  %s: %s  %d / %d 本・%d 日  %s〜%s  z(低い / 高い)%s / %s" % (label, "%.2f%%" % (100 * s["rate"]) if s["n"] else "-", s["wins"], s["n"], s["days"], s["first"], s["last"], f(s["z_低い水準"]), f(s["z_高い水準"])))
def span(rows): s = summ(rows); return {k: s[k] for k in ("days", "first", "last")}
def spt(o): return "%d 日、%s〜%s" % (o["days"], o["first"], o["last"])
def halves(sec, label, rows): row(sec, label, rows); row(sec, label + " 前半", first(rows)); row(sec, label + " 後半", second(rows))
arrow = lambda g, v: "(F%+d → F%+d 分)" % VAR[g][v]
P("-- (i)(ii) 主・0.5 pip 不利・1 分遅れ・2 分遅れ")
for g in GROUPS:
    halves("i_ii", "%s 主%s" % (GN[g], arrow(g, "main")), M_[g]); halves("i_ii", "%s 0.5 pip 不利" % GN[g], T(LEG[g]["main"], "w05"))
    halves("i_ii", "%s 1 分遅れ%s" % (GN[g], arrow(g, "delay1")), T(LEG[g]["delay1"])); halves("i_ii", "%s 2 分遅れ%s" % (GN[g], arrow(g, "delay2")), T(LEG[g]["delay2"]))
P("-- (iii) 1.0 pip 不利、1 分遅れ + 0.5 pip 不利、差が 3 pip 未満の本の割合"); MARGIN = {}
for g in GROUPS:
    row("iii", "%s 1.0 pip 不利" % GN[g], T(LEG[g]["main"], "w10")); row("iii", "%s 1 分遅れ + 0.5 pip 不利" % GN[g], T(LEG[g]["delay1"], "w05")); o = [r for r in LEG[g]["main"] if r["ok"]]
    MARGIN[g] = {"n": len(o), "under_3pip": sum(abs(r["raw"]) < 60 for r in o), "tie": sum(r["raw"] == 0 for r in o), **span(M_[g])}; P("  %s 勝ち負けの差が 3 pip 未満: %d / %d 本 = %.1f%%(%s。同値 %d 本)" % (GN[g], MARGIN[g]["under_3pip"], len(o), 100 * MARGIN[g]["under_3pip"] / len(o), spt(MARGIN[g]), MARGIN[g]["tie"]))
P("-- (iv) 定刻の形(本番と同じ時刻。〜2026-08-28 の土台の再現は上)"); SAME = {}
for g in GROUPS:
    row("iv", "%s 定刻%s" % (GN[g], arrow(g, "ontime")), T(LEG[g]["ontime"])); a = {r[:2]: r[2] for r in M_[g]}; b = {r[:2]: r[2] for r in T(LEG[g]["ontime"])}; ks = sorted(a.keys() & b.keys())
    SAME[g] = {"both": len(ks), "same": sum(a[k] == b[k] for k in ks), **span([(*k, a[k]) for k in ks]), "main_win_ontime_loss": ["%s %s" % k for k in ks if a[k] and not b[k]], "main_loss_ontime_win": ["%s %s" % k for k in ks if b[k] and not a[k]]}
    P("  %s 主と定刻で勝ち負けが同じ: %d / %d 本 = %.1f%%(%s。主だけ勝ち %d・定刻だけ勝ち %d)" % (GN[g], SAME[g]["same"], len(ks), 100 * SAME[g]["same"] / len(ks), spt(SAME[g]), len(SAME[g]["main_win_ontime_loss"]), len(SAME[g]["main_loss_ontime_win"])))
P("-- (v) 判定を値決めの時刻に止めた形(Deriv では 59 分の契約に当たる)")
for g in GROUPS: row("v", "%s%s" % (GN[g], arrow(g, "fixstop")), T(LEG[g]["fixstop"]))
P("-- (vi) 内訳(主の数え方)")
for p in PAIRS: halves("vi", "直後 %s(%s)" % (p, POST_SIDE[p]), [r for r in M_["post"] if r[1] == p])
halves("vi", "直前 株高の月の PUT", SIDE["PUT"]); halves("vi", "直前 株高でない月の CALL", SIDE["CALL"])
for g in GROUPS:
    m = M_[g]
    for y in range(2012, 2027): row("vi", "%s %d 年" % (GN[g], y), [r for r in m if r[0].year == y])
    for i in range(3): row("vi", "%s 期間 %s" % (GN[g], PER3[i][0]), per(m, i))
    row("vi", "%s 夏" % GN[g], [r for r in m if bst(r[0])]); row("vi", "%s 冬" % GN[g], [r for r in m if not bst(r[0])])
    row("vi", "%s 計算の窓が 1 分の頃(〜2015-02-14)" % GN[g], [r for r in m if r[0] < WIDE]); row("vi", "%s 計算の窓が 5 分(2015-02-15〜)" % GN[g], [r for r in m if r[0] >= WIDE])
    for k, f in MARK.items(): row("vi", "%s %sを外す" % (GN[g], k), [r for r in m if not f(r[0])])
    row("vi", "%s 直近 12 か月(%s〜%s)" % (GN[g], *R12), [r for r in m if R12[0] <= r[0] <= R12[1]])
P("-- (vii) 合図の外(直後の形)"); row("vii", "株高だが 2.5% 以下の月末", T(OUT1)); row("vii", "株高でない月末", T(OUT2))
P("-- (viii) 直前の EURUSD・GBPUSD・AUDUSD の CALL(株高の月。F − 59 → F + 1 分)"); row("viii", "直前 3 通貨の CALL", T(P3L))
for p in PRE3: row("viii", "直前 %s の CALL" % p, [r for r in T(P3L) if r[1] == p])
P("-- (x) 買値どうし・売値どうしと、売り買いの幅")
for g in GROUPS:
    row("x", "%s 買値どうし" % GN[g], T(LEG[g]["main"], "wbid")); row("x", "%s 売値どうし" % GN[g], T(LEG[g]["main"], "wask"))
    SPREAD[g].update(span(M_[g]))
    for nm in ("建て", "判定"): v = SPREAD[g][nm]; P("  %s %sの足の幅(%d 本・%s): 中央値 %.2f pip・最大 %.2f pip(%s)、買値 ≥ 売値 %d 本。通貨ごとの 中央値・最大 %s" % (GN[g], nm, SPREAD[g]["n"], spt(SPREAD[g]), v["median_pip"], v["max_pip"], v["max_at"], v["bid_ge_ask"], v["per_pair_median_max"]))
P("-- 比べる相手(月末でない月〜金)の数字"); CMPSUM = {}
for g in GROUPS:
    c = CM[g]; CMPSUM[g] = {"全体": summ(c), "前半": summ(first(c)), "後半": summ(second(c)), "月末の前の 3 日を除く": summ([r for r in c if r[0] not in PRE3D])}
    for k, s in CMPSUM[g].items(): P("  %s 月末でない日 %s: %d / %d 本 = %.3f%%(%d 日、%s〜%s)" % (GN[g], k, s["wins"], s["n"], 100 * s["rate"], s["days"], s["first"], s["last"]))
P("-- にせの時刻(ロンドンの時刻)。後の 15 通りは、月末でない日の同じ時刻の率も並べる"); PLT = {}
CPL = {g: {t: T(make(g, CDAYS[g], (t, t + 60))) for t in FAKE_POST} for g in GROUPS}
for g in GROUPS:
    one = lambda t: {"london": lab(t), "utc_summer": lab(t - 60), "utc_winter": lab(t), "n": len(PL[g][t]), "wins": wins(PL[g][t]), "rate": wins(PL[g][t]) / len(PL[g][t]), **span(PL[g][t]), "n_ex1231": len(no1231(PL[g][t])), "wins_ex1231": wins(no1231(PL[g][t]))}
    PLT[g] = {"前": [one(t) for t in FAKE_PRE], "後": [dict(one(t), other_days_n=len(CPL[g][t]), other_days_wins=wins(CPL[g][t]), other_days_rate=wins(CPL[g][t]) / len(CPL[g][t]), other_days_days=nday(CPL[g][t]), other_days_first=span(CPL[g][t])["first"], other_days_last=span(CPL[g][t])["last"]) for t in FAKE_POST]}
    PLT[g]["前の平均"] = sum(x["rate"] for x in PLT[g]["前"]) / 15; PLT[g]["後の平均"] = sum(x["rate"] for x in PLT[g]["後"]) / 15; PLT[g]["後の時刻の月末でない日の平均"] = sum(x["other_days_rate"] for x in PLT[g]["後"]) / 15
    P("  %s 前(平均 %.3f%%): " % (GN[g], 100 * PLT[g]["前の平均"]) + " ".join("%s %d/%d=%.1f%%" % (x["london"], x["wins"], x["n"], 100 * x["rate"]) for x in PLT[g]["前"]))
    P("  %s 後(平均 %.3f%%): " % (GN[g], 100 * PLT[g]["後の平均"]) + " ".join("%s %d/%d=%.1f%%" % (x["london"], x["wins"], x["n"], 100 * x["rate"]) for x in PLT[g]["後"]))
    P("     月末でない日の同じ時刻(平均 %.3f%%): " % (100 * PLT[g]["後の時刻の月末でない日の平均"]) + " ".join("%s %d/%d=%.1f%%" % (x["london"], x["other_days_wins"], x["other_days_n"], 100 * x["other_days_rate"]) for x in PLT[g]["後"]))
# --- (ix) Deriv の 1 分足との向きの一致 ---
P("-- (ix) Deriv の 1 分足(建ての分の足の open = 建値、判定の分の 1 つ前の足の close = 判定の値)と FXCM の中値の向き(正・負・0)の一致")
sgn = lambda v: (v > 0) - (v < 0); DV = {}
def deriv_load(p):
    fs = sorted(glob.glob(os.path.join(DERIV, "frx" + p, "*.json.gz"))); out = {}
    for fn in fs:
        with gzip.open(fn, "rt") as f:
            for c in json.load(f, parse_float=Decimal): out[int(c["epoch"])] = (Decimal(c["open"]), Decimal(c["close"]))
    return out, [os.path.basename(f)[:10] for f in fs]
def deriv_cmp(p, group):
    cd, ds = CD[p]; oe, ox = VAR[group]["main"]; ep = lambda t: calendar.timegm(t.timetuple()); o = {}
    sets = (("主の数えた通貨・日", [r for r in LEG[group]["main"] if r["p"] == p and r["ok"] and ds[0] <= str(r["D"]) <= ds[-1]]),
            ("月末でない月〜金(主と同じ時刻・合図は問わない)", [r for r in (leg(group, p, d, POST_SIDE[p] if group == "post" else (pre_side(d) or "CALL"), oe, ox) for d in CMP if ds[0] <= str(d) <= ds[-1]) if r["ok"]]))
    for nm, rs in sets:
        hv = []; no = []
        for r in rs:
            a, b = cd.get(ep(r["te"])), cd.get(ep(r["tx"] - dt.timedelta(minutes=1)))
            if a and b: hv.append((r, b[1] - a[0]))
            else: no.append(str(r["D"]))
        ds_ = sorted(str(r["D"]) for r, _ in hv); o[nm] = {"fxcm_units": len(rs), "with_deriv": len(hv), "agree": sum(sgn(v) == sgn(r["raw"]) for r, v in hv), "win_same": sum((sgn(v) == (1 if r["side"] == "CALL" else -1)) == r["win"] for r, v in hv), "days": len(set(ds_)), "first": ds_[0] if ds_ else None, "last": ds_[-1] if ds_ else None,
            "disagree": ["%s: FXCM の S の差 %+d / Deriv の差 %+f" % (r["D"], r["raw"], v) for r, v in hv if sgn(v) != sgn(r["raw"])], "fxcm_tie": sum(r["raw"] == 0 for r, _ in hv), "deriv_tie": sum(v == 0 for _, v in hv), "no_deriv_candle": no}
        x = o[nm]; P("  %s %s・%s: 向きが一致 %d / %d 本%s(%s〜%s。FXCM で数えられる %d 本、Deriv の足が無い %s)。一致しない %s" % (p, GN[group], nm, x["agree"], x["with_deriv"], " = %.1f%%" % (100 * x["agree"] / x["with_deriv"]) if hv else "", x["first"], x["last"], x["fxcm_units"], no or "なし", x["disagree"] or "なし"))
    return o
_has = lambda p: DERIV != "-" and bool(glob.glob(os.path.join(DERIV, "frx" + p, "*.json.gz")))
CD = {p: deriv_load(p) for p in DERIV_USE + DERIV_ALSO if _has(p)}
for p in DERIV_USE:
    if p in CD: DV[p] = {"candle_days": len(CD[p][1]), "candle_first": CD[p][1][0], "candle_last": CD[p][1][-1], "直後": deriv_cmp(p, "post")}
DV["無し"] = [p for p in PAIRS if p not in DV]; P("  無し: " + " ".join(DV["無し"]))
ALSO = {}
for p in DERIV_ALSO:
    if p in CD and all(q in CD for q in DERIV_USE) and set(CD[DERIV_USE[0]][1]) <= set(CD[p][1]):
        P("  別の読み(参考。%s も USDJPY と同じ日数がそろっている): " % p); ALSO[p] = {"candle_days": len(CD[p][1]), "直後": deriv_cmp(p, "post"), "直前": deriv_cmp(p, "pre")}
DV["別の読み(参考)"] = ALSO

# ---------- 9. (p) 2 業者を合わせた落ち込みの比べ ----------
P("\n【7. (p) 全体に入れる比べ(土台 = q185 の「(a) v1.61 = 6 本とも」。比だけを出す)】")
if repro:
    src126 = open(os.path.join(RES, "q126_15y_portfolio.py"), encoding="utf-8").read()
    def unit_of(name): v = set(re.findall(r'add\("%s",ds,(\d+),' % re.escape(name), src126)); assert len(v) == 1, name; return float(v.pop())       # q126 の同じ群の 1 本の額(q126 の文から読む。ここには書かない・出さない)
    UNIT = {"post": unit_of("月末の直後"), "pre": unit_of("月末 USDCHF")}; K = L.V50_SCALE / L.V30_SCALE; assert (L.V50_SCALE, L.V30_SCALE) == (2.23, 1.34) and all(c in G for c in ME3) and "仲値" in G
    DR = {g: [r for r in M_[g] if r[0] <= Q125_END] for g in GROUPS}; PF["added_rows"] = {g: summ(DR[g]) for g in GROUPS}
    P("足す列(主の数え方、L 〜%s): 直後 %d 日・%d 本(勝ち %d)、直前 USDCHF %d 日(勝ち %d)(%s)" % (Q125_END, nday(DR["post"]), len(DR["post"]), wins(DR["post"]), nday(DR["pre"]), wins(DR["pre"]), reg("(p) の足す列の日数・本数", [64, 319, 170], [nday(DR["post"]), len(DR["post"]), nday(DR["pre"])])))
    BASES = (("q185 の形のまま", lambda c: 1.0, 1.0, ()), ("年始からの本番の比率に直した形", lambda c: 1.0 if c == "仲値" else K, K, (L.V50_HALF_AT, L.V50_RESTORE_AT)))      # 名前、列ごとの倍率、足す列の倍率、with_rule の線(空 = q185 の値のまま)
    SETS = (("直後だけ", ("post",)), ("直前 USDCHF だけ", ("pre",)), ("両方", ("post", "pre"))); RULES = ("決まり込み", "決まりなし")
    def dcol(rows, unit, pay):
        o = collections.defaultdict(float)
        for D, p, w in rows: o[str(D)] += unit * pay if w else -unit
        return o
    def series(days, cols, wt, lines, dcols=(), kadd=1.0, alpha=0.0):
        """日ごとの損益(決まり込み・決まりなし)→ meas。土台の列 + 足す列(大きさ α)。どの列にも同じ全体の倍率 SC を掛ける。"""
        MM = np.array([[SC * cols[c].get(k, 0.0) for c in G] + [SC * dc.get(k, 0.0) for dc in dcols] for k in days]); w = np.array([wt(c) if c in FORM else 0.0 for c in G] + [alpha * kadd] * len(dcols)); ENV["M"] = MM
        return {"決まり込み": meas(days, ENV["with_rule"](w, *lines)), "決まりなし": meas(days, MM @ w)}
    def replaced(rows, g, scope):
        """scope(前半 = 2019 年まで / 後半 = 2020 年から / 15 年)の中で、直後は勝ちの本数が多い日から 2 日、直前は新しい勝ちから 2 本を負けにする。"""
        inside = [r for r in rows if scope == "15 年" or (scope == "前半") == (r[0].year < 2020)]; new, units = (repl_day if g == "post" else repl_leg)(inside); mp = {r[:2]: r[2] for r in new}
        return [(D, p, mp.get((D, p), w)) for D, p, w in rows], units
    _bcache = {}
    def compare(base, pay, alpha, groups, rows, cols=COL, tag="", do_repl=True):
        bname, wt, kadd, lines = base; days = sorted({k for c in G for k in cols[c]} | {str(r[0]) for g in groups for r in rows[g]}); kk = (bname, tag, tuple(days))
        if kk not in _bcache: _bcache[kk] = series(days, cols, wt, lines)
        b = _bcache[kk]; a = series(days, cols, wt, lines, [dcol(rows[g], UNIT[g], pay) for g in groups], kadd, alpha)
        o = {"axis_days": len(days), "axis_first": days[0], "axis_last": days[-1], "p1": {}, "p2": {}, "calendar_year_dd_ratio": {r: {str(y): (a[r]["年"][y] / v if v > 0 else None) for y, v in b[r]["年"].items()} for r in RULES}}
        for r in RULES:
            for h in ("前半", "後半"): o["p1"]["%s・%s" % (r, h)] = {"base": b[r][h]["ratio"], "added": a[r][h]["ratio"], "met": a[r][h]["ratio"] >= b[r][h]["ratio"]}
            B, A = b[r]["15 年"], a[r]["15 年"]; o["p2"][r] = {"dd_ratio": A["dd"] / B["dd"], "met": A["dd"] <= 1.05 * B["dd"], "base_dd": [B["dd_from"], B["dd_to"]], "added_dd": [A["dd_from"], A["dd_to"]], "ratio_15y": [B["ratio"], A["ratio"]], "profit_ratio_15y": A["py"] / B["py"],
                "halves": {h: {"dd_ratio": a[r][h]["dd"] / b[r][h]["dd"], "base_dd": [b[r][h]["dd_from"], b[r][h]["dd_to"]], "added_dd": [a[r][h]["dd_from"], a[r][h]["dd_to"]]} for h in ("前半", "後半")}}
        o["met_p1"] = all(v["met"] for v in o["p1"].values()); o["met_p2"] = all(v["met"] for v in o["p2"].values()); o["met"] = o["met_p1"] and o["met_p2"]
        if do_repl:
            o["repl"] = {}; oks = []
            for scope in ("前半", "後半", "15 年"):
                rr = {g: replaced(rows[g], g, scope) for g in groups}; a2 = series(days, cols, wt, lines, [dcol(rr[g][0], UNIT[g], pay) for g in groups], kadd, alpha); o["repl"][scope] = {"units": {GN[g]: rr[g][1] for g in groups}}
                for r in RULES:
                    ok = a2[r]["15 年"]["dd"] <= 1.05 * b[r]["15 年"]["dd"] if scope == "15 年" else a2[r][scope]["ratio"] >= b[r][scope]["ratio"]; oks.append(ok)
                    o["repl"][scope][r] = {"value": a2[r]["15 年"]["dd"] / b[r]["15 年"]["dd"] if scope == "15 年" else a2[r][scope]["ratio"], "met": ok}
            o["met_repl"] = all(oks)
        return o
    PF.update(computed=True, runs={}, status={}, size_ratio_post_to_pre=UNIT["post"] / UNIT["pre"]); PC = lambda a, b: "%+.2f%%" % (100 * (a / b - 1))
    for lname, _, _, pay in LINES:
        for alpha in (0.5, 1.0):
            for sname, groups in SETS:
                rs = {b[0]: compare(b, pay, alpha, groups, DR) for b in BASES}; kk = "%s・α=%.1f・%s" % (lname, alpha, sname); PF["runs"][kk] = rs; met = [o["met"] for o in rs.values()]
                PF["status"][kk] = "満たさない" if not any(met) else "ぎりぎり(片方の土台でだけ満たす)" if not all(met) else "満たす" if all(o["met_repl"] for o in rs.values()) else "ぎりぎり(足す列の置き換えで外れる)"
                P("\n ◆ %s → %s%s" % (kk, PF["status"][kk], "" if alpha == 0.5 else "(並べるだけ)"))
                for bname, o in rs.items():
                    P("   [%s] (p1) %s・(p2) %s・置き換え後 %s(軸 %d 日、%s〜%s)" % (bname, yn(o["met_p1"]), yn(o["met_p2"]), yn(o["met_repl"]), o["axis_days"], o["axis_first"], o["axis_last"]))
                    for k_, v in o["p1"].items(): r_, h_ = k_.split("・"); q = o["repl"][h_][r_]; P("      (p1) %s: %.3f → %.3f(%s)%s | 置き換え後 %.3f(%s)%s" % (k_, v["base"], v["added"], PC(v["added"], v["base"]), yn(v["met"]), q["value"], PC(q["value"], v["base"]), yn(q["met"])))
                    for r_, v in o["p2"].items(): q = o["repl"]["15 年"][r_]; P("      (p2) %s: 15 年の最大の落ち込みの比 %.4f %s | 置き換え後 %.4f %s | 土台 %s → %s、足した後 %s → %s | 15 年の 利益 ÷ 落ち込み %.3f → %.3f、年の利益の比 %.4f" % (r_, v["dd_ratio"], yn(v["met"]), q["value"], yn(q["met"]), *v["base_dd"], *v["added_dd"], *v["ratio_15y"], v["profit_ratio_15y"]))
                    for r_ in RULES: P("      暦年ごとの最大の落ち込みの比(%s): %s" % (r_, " ".join("%s:%s" % (y, "-" if v is None else "%.3f" % v) for y, v in o["calendar_year_dd_ratio"][r_].items())))
    PF["judgement"] = {}
    for lname, *_ in LINES:
        okg = tuple(g for g in GROUPS if EV[g][lname]["label"] == "門待ち"); sname = {("post", "pre"): "両方", ("post",): "直後だけ", ("pre",): "直前 USDCHF だけ"}.get(okg)         # (a)〜(g) をぎりぎりでなく全部満たした群
        PF["judgement"][lname] = {"groups_a_to_g_met_not_borderline": [GN[g] for g in okg], "result": PF["status"]["%s・α=0.5・%s" % (lname, sname)] if sname else "判定の対象なし((a)〜(g) をぎりぎりでなく満たした群が無い)。足す形は提案しない"}
        P("\n (p) の判定(%s): (a)〜(g) をぎりぎりでなく満たした群 = %s → %s" % (lname, PF["judgement"][lname]["groups_a_to_g_met_not_borderline"] or "なし", PF["judgement"][lname]["result"]))
    P("\n -- 並べるだけ: ザオプションの月末の 3 群だけの列と、それに Deriv の列を足した列(決まりなし。どの列も同じ倍率が掛かるので、土台 2 つで比は同じ)"); PF["month_end_only"] = {}
    ddmax = lambda v: float((np.maximum.accumulate(np.maximum(np.cumsum(v), 0)) - np.cumsum(v)).max())
    for lname, _, _, pay in LINES:
        for alpha in (0.5, 1.0):
            for sname, groups in SETS:
                dcs = {g: dcol(DR[g], UNIT[g], pay) for g in groups}; days = sorted({k for c in ME3 for k in COL[c]} | {k for dc in dcs.values() for k in dc}); me = np.array([sum(COL[c].get(k, 0.0) for c in ME3) for k in days]); al = me + np.array([alpha * sum(dc.get(k, 0.0) for dc in dcs.values()) for k in days])
                o = {"days": len(days), "first": days[0], "last": days[-1], "dd_ratio": ddmax(al) / ddmax(me), "worst_day_ratio": float(al.min() / me.min()), "worst_day": [days[int(me.argmin())], days[int(al.argmin())]]}
                if "post" in groups: a, b = dcs["post"], COL["月末の直後"]; ks = sorted(k for k in a if k in b); o.update(post_same_sign=sum(sgn(a[k]) == sgn(b[k]) for k in ks), post_both_days=len(ks), post_sign_differs=[k for k in ks if sgn(a[k]) != sgn(b[k])])
                PF["month_end_only"]["%s・α=%.1f・%s" % (lname, alpha, sname)] = o
                P("   %s・α=%.1f・%s(%d 日、%s〜%s): 最大の落ち込みの比 %.3f、いちばん悪い 1 日の比 %.3f%s" % (lname, alpha, sname, o["days"], o["first"], o["last"], o["dd_ratio"], o["worst_day_ratio"], "、直後の群どうしで同じ日の損益の符号が一致 %d / %d 日 = %.1f%%" % (o["post_same_sign"], o["post_both_days"], 100 * o["post_same_sign"] / o["post_both_days"]) if "post" in groups else ""))
    # 日付の軸は、除いた後の土台の日付と足す列の日付を合わせたもの。軸に 12/31 を残す読み方だと前半が 1 日長くなり、比の値が 0.03% 動くだけで、変化(%)と満たす・満たさないは同じ(2 人の実装の違いはここだけだった)
    P("\n -- 並べるだけ: 12 月 31 日の回を、土台の月末の 3 群と Deriv の列の両方から除いた比べ(α = 0.5)")
    C2 = {c: {k: v for k, v in COL[c].items() if not (c in ME3 and k[5:] == "12-31")} for c in G}; DR2 = {g: no1231(DR[g]) for g in GROUPS}; PF["x1231"] = {"removed_from_base": {c: sorted(k for k in COL[c] if k[5:] == "12-31") for c in ME3}, "removed_from_added": {GN[g]: sorted({str(r[0]) for r in DR[g] if is1231(r[0])}) for g in GROUPS}, "runs": {}}
    for lname, _, _, pay in LINES:
        for sname, groups in SETS:
            rs = {b[0]: compare(b, pay, 0.5, groups, DR2, cols=C2, tag="x1231", do_repl=False) for b in BASES}; PF["x1231"]["runs"]["%s・α=0.5・%s" % (lname, sname)] = rs
            for bname, o in rs.items(): P("   %s・%s [%s]: (p1) %s(%s)、(p2) %s(%s)" % (lname, sname, bname, yn(o["met_p1"]), " ".join("%s %s" % (k_, PC(v["added"], v["base"])) for k_, v in o["p1"].items()), yn(o["met_p2"]), " ".join("%s %.4f" % (r_, v["dd_ratio"]) for r_, v in o["p2"].items())))
else: P("土台の数字が記録と合わない(または作れない)ので、比べない")

# ---------- 10. 書き出し ----------
os.makedirs(OUT, exist_ok=True); tm = lambda t: t.strftime("%Y-%m-%d %H:%M"); HDR = ["group", "ldn_date", "pair", "side", "variant", "entry_utc", "exit_utc", "entry_value", "exit_value", "win", "counted", "reason_if_not_counted"]
def out_line(gname, r, variant, k, val):
    h = [gname, str(r["D"]), r["p"], r["side"], variant, tm(r["te"]), tm(r["tx"])]
    if not r["ok"]: v = [("" if z is None else {"S": z[0] + z[1], "bid": z[0], "ask": z[1]}[val]) for z in (r["e"], r["x"])]; return h + v + ["", 0, r["why"]]      # 片方だけある足の値は残す
    return h + list({"S": (r["se"], r["sx"]), "bid": (r["e"][0], r["x"][0]), "ask": (r["e"][1], r["x"][1])}[val]) + [int(r[k]), 1, ""]
VOUT = (("main", "main", "win", "S"), ("adverse05", "main", "w05", "S"), ("adverse10", "main", "w10", "S"), ("delay1", "delay1", "win", "S"), ("delay1_adverse05", "delay1", "w05", "S"), ("delay2", "delay2", "win", "S"), ("ontime", "ontime", "win", "S"), ("fixstop", "fixstop", "win", "S"), ("bid", "main", "wbid", "bid"), ("ask", "main", "wask", "ask"))
def dump(name, header, rows):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as f: w = csv.writer(f, lineterminator="\n"); w.writerow(header); w.writerows(rows)
dump("rows.csv", HDR, [out_line(g, r, vn, k, val) for g in GROUPS for vn, s_, k, val in VOUT for r in LEG[g][s_]])
dump("rows_display.csv", HDR, [out_line(n_, r, "main", "win", "S") for n_, ls in (("vii_post_up_le_2.5", OUT1), ("vii_post_not_up", OUT2), ("viii_pre_3pairs_up_call", P3L)) for r in ls])
dump("placebo.csv", ["group", "time_label", "n", "wins"], [[g, x["london"], x["n"], x["wins"]] for g in GROUPS for s_ in ("前", "後") for x in PLT[g][s_]])
dump("placebo_detail.csv", ["group", "before_after", "london_time", "utc_summer", "utc_winter", "days", "first", "last", "n", "wins", "n_ex1231", "wins_ex1231", "other_days_days", "other_days_first", "other_days_last", "other_days_n", "other_days_wins"], [[g, s_, x["london"], x["utc_summer"], x["utc_winter"], x["days"], x["first"], x["last"], x["n"], x["wins"], x["n_ex1231"], x["wins_ex1231"]] + [x.get("other_days_" + k, "") for k in ("days", "first", "last", "n", "wins")] for g in GROUPS for s_ in ("前", "後") for x in PLT[g][s_]])
_c = sorted((r for g in GROUPS for r in CL[g] if r["ok"]), key=lambda r: (r["D"], PAIRS.index(r["p"]), r["side"]))
dump("compare.csv", ["date", "pair", "side", "win"], [[r["D"], r["p"], r["side"], int(r["win"])] for r in _c])
dump("compare_detail.csv", ["group", "date", "pair", "side", "entry_utc", "exit_utc", "entry_value", "exit_value", "win", "mtd_pct", "in_3_days_before_month_end"], [[r["g"], r["D"], r["p"], r["side"], tm(r["te"]), tm(r["tx"]), r["se"], r["sx"], int(r["win"]), sig(r["D"])["mtd_pct"], int(r["D"] in PRE3D)] for r in _c])
def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (dt.date, dt.datetime)): return str(o)
    if hasattr(o, "item"): o = o.item()
    return None if isinstance(o, float) and not math.isfinite(o) else o
SUMMARY = {}; _r = lambda x, k=6: round(x, k) if isinstance(x, float) else x
for g in GROUPS:
    lo, hi = EV[g]["低い水準"], EV[g]["高い水準"]; both = "(高い水準の時だけ)" if hi["label"] == "門待ち" and lo["label"] != "門待ち" else ""      # 文面の「高い水準でだけ満たす時」
    SUMMARY[GL[g]] = {"main": "%d / %d" % (MAINS[g]["wins"], MAINS[g]["n"]), "days": MAINS[g]["days"], "低い水準": {"label": lo["label"], "reason": lo["reason"], "status": lo["status"], "z": lo["z"]}, "高い水準": {"label": hi["label"] + both, "reason": hi["reason"], "status": hi["status"], "z": hi["z"]}, "(r)": {nm: EV[g][nm]["r"]["status"] for nm, *_ in LINES} if g == "post" else "対象外(受け皿は直後の群だけ)", "(s)": SREAD[g]}
RESULT = {"id": "Q224", "note": "金額は出していない(率・本数・比だけ)。門はまだ読めていない(数える最初の日は 2027-01-29)ので、合否は仮。", "summary": SUMMARY, "lines": {nm: {"breakeven": be / 10000, "pass_line": ps / 10000, "win_payoff_per_stake": pay} for nm, be, ps, pay in LINES}, "registered_counts_check": REG,
          "bars": BARINFO, "calendar": CAL, "signal": SIGCHK, "bar_presence": BARS, "comparison_days_calendar": CMPINFO, "placebo_bar_presence": PLINFO, "calendar_table_check": CALCMP, "gate": GATE, "repro_iv": REPRO, "recon_q125_functions": RECON, "main": MAINS, "criteria": EV, "s_discounted_rate": SREAD,
          "display": DISP, "margin_iii": MARGIN, "same_as_ontime_iv": SAME, "spread_x": SPREAD, "comparison_days": CMPSUM, "placebo": PLT, "deriv_ix": DV, "portfolio_p": PF}
with open(os.path.join(OUT, "result.json"), "w", encoding="utf-8") as f: json.dump(clean(RESULT), f, ensure_ascii=False, indent=1)
# 小さい表(値段も金額も入れない)
_by = {}
for g in GROUPS:
    for vn, s_, k, val in VOUT:
        for r in LEG[g][s_]: _by.setdefault((g, str(r["D"]), r["p"], r["side"]), {})[vn] = int(r[k]) if r["ok"] else ""
dump("q224_units.csv", ["group", "ldn_date", "pair", "side"] + [v[0] for v in VOUT], [list(k) + [v[x[0]] for x in VOUT] for k, v in _by.items()])
dump("q224_placebo.csv", ["group", "before_after", "london_time", "days", "n", "wins", "n_ex1231", "wins_ex1231", "other_days_n", "other_days_wins"], [[g, s_, x["london"], x["days"], x["n"], x["wins"], x["n_ex1231"], x["wins_ex1231"], x.get("other_days_n", ""), x.get("other_days_wins", "")] for g in GROUPS for s_ in ("前", "後") for x in PLT[g][s_]])
_cond = []
for g in GROUPS:
    for nm, *_ in LINES:
        e = EV[g][nm]
        for ck, parts in clean(e["conditions"]).items():
            for q in (parts if isinstance(parts, list) else [parts]):
                if isinstance(q, dict): _cond.append([GN[g], nm, ck, e["r"]["status"] if ck == "r" else e["status"].get(ck, ""), q.get("name", ""), q.get("n", ""), q.get("wins", ""), _r(q.get("rate", "")), q.get("met", ""), q.get("repl_wins", ""), " ".join(q.get("repl_units") or []), q.get("met_repl", ""), q.get("need_wins", ""), _r(q.get("z", q.get("diff_pt", "")), 4), q.get("met_x1231", "")])
dump("q224_conditions.csv", ["group", "line", "condition", "status", "part", "n", "wins", "rate", "met", "repl_wins", "repl_units", "met_after_repl", "need_wins", "z_or_diff_pt", "met_ex1231"], _cond)
if PF["computed"]:
    dump("q224_p.csv", ["line_alpha_set", "base", "kind", "rule", "span", "value_base", "value_added", "ratio", "met", "met_after_repl"],
         [[kk, bn, "p1", *k_.split("・"), _r(v["base"], 4), _r(v["added"], 4), _r(v["added"] / v["base"], 4), v["met"], o["repl"][k_.split("・")[1]][k_.split("・")[0]]["met"]] for kk, rs in PF["runs"].items() for bn, o in rs.items() for k_, v in o["p1"].items()]
         + [[kk, bn, "p2", r_, "15 年", "", "", _r(v["dd_ratio"], 4), v["met"], o["repl"]["15 年"][r_]["met"]] for kk, rs in PF["runs"].items() for bn, o in rs.items() for r_, v in o["p2"].items()])
with open(os.path.join(OUT, "q224_summary.json"), "w", encoding="utf-8") as f:
    json.dump(clean({"id": "Q224", "note": RESULT["note"], "summary": SUMMARY, "p_judgement": PF.get("judgement"), "p_status": PF.get("status"), "comparison_days": CMPSUM, "deriv_ix": DV, "repro_iv": REPRO}), f, ensure_ascii=False, indent=1)
P("\n" + "=" * 110); P("【まとめ(門はまだ。合否は仮。低い水準の線を先に書く)】")
for g in GROUPS:
    s = SUMMARY[GL[g]]; P("%s: 主 %s = %.2f%%(%d 日)" % (GL[g], s["main"], 100 * MAINS[g]["rate"], s["days"]))
    for nm, *_ in LINES: P("   %s: %s — %s | %s | z %.2f%s" % (nm, s[nm]["label"], s[nm]["reason"], " ".join("(%s)%s" % kv for kv in s[nm]["status"].items()), s[nm]["z"], " | (r) %s" % s["(r)"][nm] if g == "post" else ""))
if PF["computed"]: P("(p): " + " / ".join("%s %s" % (k, v["result"]) for k, v in PF["judgement"].items())); P("    並べるだけ(α = 0.5): " + " / ".join("%s %s" % (k, v) for k, v in PF["status"].items() if "α=0.5" in k))
P("(s) 割り引いた読み: 直後 %.2f%%・直前 %.2f%%" % (100 * SREAD["post"], 100 * SREAD["pre"])); P("書き出し: " + ", ".join(sorted(os.listdir(OUT))))
