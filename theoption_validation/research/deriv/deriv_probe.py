#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deriv の公開 API(鍵なし・読むだけ)から、Rise(CALL)/ Fall(PUT)の提示(払い戻し)を記録する。発注はしない。口座にも触れない。
(追補292、ユーザー決定 2026-12-14「進めて」。2026-12-28: 提示の記録を 1 本にまとめた。追補407 の残りの候補と Q223 の門の読み取り用。
 同日の点検で直した点: 黙った接続を閉じ終わるのを待たずにつなぎ直す / 定刻の前のつなぎ直しは定刻の 1 秒前までに開いた時だけ乗り換える / 前の値は定刻の 10 秒前までに聞き終える /
   前の値は、返ってきた値の時刻が聞いた時刻より後なら使わない)

記録: deriv_quotes.csv に 1 提示 1 行で足す(列は今までと同じ 15 列)。倍率 = 払い戻し ÷ 賭け金。t_utc はその行の返事を受け取った時刻(秒まで)。
窓口: wss://api.derivws.com/trading/v1/options/ws/public(認証なし)。出す依頼は proposal(提示)と ticks_history(前の値を 1 つ。start は付けない)だけ。
制限: proposal は毎分 80 回 → 1 回の起動は MAX_PROPOSALS 回まで、どの 60 秒にも PER_MIN 回まで。同じ中身の依頼は 1 回の起動で 1 度だけ
  (出し直すのは、返事を受け取れずに接続をつなぎ直した時の 1 回だけ。断られた依頼・返事が遅いだけの提示は出し直さない)。

読む形(時刻は UTC。定刻の 12 分前〜12 分後に起動した時だけ読む。土日は読まない):
  uj00・uj00_fix 15:00 / night02・night02_fix 17:00 / uj05・uj05_fix 20:00 / ea08 23:00 / fix_post_w 16:00 … 今までと同じ
  nakane16・nakane・nakane20  00:55(09:55 JST)。円の 4 通貨の 16 分・15 分・20 分。16 分の PUT を 4 通貨ぶん最初に聞く(Q223 の門)
  fix_pre_s / fix_pre_w       ロンドン 15:00 の 60 分。英国の夏時間の日は fix_pre_s(14:00)、冬時間の日は fix_pre_w(15:00)だけが出る
  roll240・roll330・roll360・roll480  NY 17:00 の 70 分前(米国の夏時間の日 19:50、冬 20:50)。NY の月〜木。8 通貨。後ろは 8 分後まで
  long330・long360            07:00。円の 4 通貨の 330 分・360 分(記録だけ)
  after330                    00:55:05(09:55:05 JST)。円の 4 通貨の 330 分(Q290。記録だけ)。Q223 の門の読み取りを遅らせないように、--only after330 で別に起動した時だけ読む
前の値(ref_spot): 定刻の ref_min_ago 分前かそれ以前の最後の値(仲値は 00:30:00、夜の形とロールは定刻の 4 時間前)。--all の時だけ、起動の時刻から数える。
  返ってきた値の時刻を確かめ、聞いた時刻より後の値なら使わずに空にする(画面に知らせる)。Deriv は、古い時刻を聞かれると、断らずに「今の値」を返すことがある(ref_price の説明を参照)。
  ※ 2026-12-28 までの行は「起動の時刻の ref_min_ago 分前」。
Q223 の門を CSV だけで読む時: spec = nakane16・contract_type = PUT の行のうち、t_utc が 00:54:50〜00:55:10 に入る最初の行を通貨ごとに取る。
  ratio が倍率、spot > ref_spot(00:30:00 の値)なら「直前に上げ」。error が市場の休み・取り扱いなしの断り(例 This market is presently closed)なら Deriv が売っていない朝、
  行が無い・窓の外・spec = connect・返事なし(TimeoutError / skipped / no response)・回数の制限(RateLimit)はこちらの都合。15 分は nakane、20 分は nakane20。
  ref_spot が空の行は、前の値だけ読めなかった行(00:30:00 の値は Deriv の公開の履歴に残るので、後からでも確かめられる。
  ただし、この記録と同じ聞き方(end だけ・1 つ)で確かめられるのは、その日のうち。翌日より後は「今の値」が返るので、1 分足の履歴で確かめる)。
画面(標準エラー)には、待つ時刻・上限で落とした数・読んだ行の数・時計の確かめ(受け取った時刻 − Deriv の提示の時刻)を出す。CSV には入れない。

使い方: python deriv_probe.py                 … 今の時刻に近い形を、すぐ読む(今までと同じ)
        python deriv_probe.py --wait          … 定刻より前(12 分以内)に起動した時は、定刻まで待ってから読む(仲値は 00:55:00、ほかは定刻 + 2 秒。待つのは最長 12 分)
        python deriv_probe.py --only roll240,roll330   … 名前を挙げた形だけ
        python deriv_probe.py --plan [--wait] [--at "2027-03-15 19:42"]   … 読む予定を出すだけ(接続しない・記録しない)
        python deriv_probe.py --all [--only 名前] [--sym 通貨] [--max 回数]   … 時刻に関係なく今すぐ(確認用)
定時の起動から --wait で使う時は、定刻の 3〜9 分前に起動する(Claude の前面のコマンドは最長 10 分で止められる。止められても、それまでに読めた行は残す)。
  コマンドの制限時間は 10 分(600000 ミリ秒)を指定すること。既定の 2 分のままだと、待っている間に止められて 1 行も残らない。
--wait の流れ: 定刻の 30 秒前に接続 → 前の値を定刻の 25〜10 秒前に聞く(接続が生きているかの確かめを兼ねる)→ 定刻ちょうど(仲値)か定刻 + 2 秒から提示を順に聞く。
"""
import os, sys, json, csv, ssl, asyncio, collections, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "wss://api.derivws.com/trading/v1/options/ws/public"; STAKE = 10; UTC = dt.timezone.utc
WINDOW_MIN = 12       # 定刻の前後この分数の間に起動した時だけ読む(Claude の定時の起動は数分遅れることがある)
MAX_PROPOSALS = 70    # 1 回の起動で出す proposal の上限(制限は毎分 80 回)
PER_MIN = 70          # どの 60 秒にもこの回数まで(超えそうな時は待つ)
PRECONNECT_S = 30     # --wait の時、読む時刻のこの秒数前に接続しておく(1 回目の接続が OPEN_TIMEOUT_S 秒の時間切れになっても、やり直しが 2 回間に合うように)
PRECONNECT_NOREF_S = 5   # 前の値を読まない形だけの時は、この秒数前(何も聞かずに長くつないだままにしない。2026-12-28: 241 秒黙っていた接続は切られた)
REF_MARGIN_S = 6      # 読む時刻より前の前の値の読み取りは、返事待ちも含めて、読む時刻のこの秒数前までに終える(残りは、つなぎ直しと、提示を定刻に出すための余裕。聞き残した前の値は提示の後で聞く)
PREFETCH_TIMEOUT_S = 4   # 読む時刻より前に前の値を聞く時、返事を待つ秒数(ふだんは 0.1 秒で返る。来なければ、つなぎ直す)
SWAP_MARGIN_S = 1.0   # 読む時刻より前のつなぎ直しは、新しい接続が読む時刻のこの秒数前までに開いた時だけ乗り換える(開かなければ、今の接続のまま定刻に出す)
OPEN_TIMEOUT_S = 10   # 接続が開くのを待つ秒数(ふだんは 0.5 秒で開く)
CLOSE_TIMEOUT_S = 3   # 閉じる時に相手の返事を待つ秒数(websockets の既定は 10 秒。黙った接続を閉じるのに 10 秒かかると、つなぎ直しが読む時刻に間に合わない)
CLOSE_WAIT_S = 5      # こちらが close の終わりを待つ上限の秒数(CLOSE_TIMEOUT_S が効かない時の歯止め)
TIMEOUT_S = 15        # 1 つの依頼の返事を待つ秒数
REF_STALE_S = 120     # 前の値が、聞いた時刻よりこの秒数を超えて古い時は、画面に知らせる(値は使う。休みの明けなど)
MAX_FAILS = 3         # 返事が続けてこの回数来なければ、残りは聞かずに行だけ残す
RATE_BACKOFF_S = 20   # proposal が回数の制限(RateLimit)で断られたら、次を出す前にこの秒数だけ待つ
MAX_BACKOFFS = 3      # その待ちは 1 回の起動でこの回数まで(断られた依頼そのものは出し直さない)

JPY4 = ("frxUSDJPY", "frxEURJPY", "frxGBPJPY", "frxAUDJPY")   # CHFJPY・CADJPY は Deriv に無い(12/14 の確認で InvalidInputAsset)
FIX4 = ("frxEURUSD", "frxGBPUSD", "frxAUDUSD", "frxUSDCHF")
ROLL8 = JPY4 + ("frxUSDCHF", "frxGBPCHF", "frxUSDMXN", "frxEURUSD")

def _nth_sun(y, m, n): f = dt.date(y, m, 1); return f + dt.timedelta(days=(6 - f.weekday()) % 7 + 7 * (n - 1))
def _last_sun(y, m): return max(dt.date(y, m, x) for x in range(25, 32) if dt.date(y, m, x).weekday() == 6)
def us_dst(d):
    """米国の夏時間の日か(3 月の第 2 日曜 〜 11 月の第 1 日曜の前日。本番 deriv_live.us_dst と同じ)。"""
    return _nth_sun(d.year, 3, 2) <= d < _nth_sun(d.year, 11, 1)
def uk_dst(d):
    """英国の夏時間の日か(3 月の最後の日曜 〜 10 月の最後の日曜の前日。deriv_fix_quotes.london_fix_utc と同じ)。"""
    return _last_sun(d.year, 3) <= d < _last_sun(d.year, 10)
def roll_hm(d): return (19, 50) if us_dst(d) else (20, 50)   # NY 17:00 の 70 分前(NY の 15:50。日付は UTC でも NY でも同じ)
def pre_s_hm(d): return (14, 0) if uk_dst(d) else None       # ロンドン 15:00(夏時間の日だけ)
def pre_w_hm(d): return None if uk_dst(d) else (15, 0)       # ロンドン 15:00(冬時間の日だけ)

# 形 = ("eod",) 次の 21:00 UTC(= 06:00 JST)満期 / ("min", 分[, 前の値を読む分数])
# when = 定刻の (時, 分) UTC、または日付から (時, 分) か None(その日は無い)を返す関数。days = 曜日(月 = 0)。offset = --wait の時に定刻の何秒後に読むか。
# late = 定刻の何分後までの起動で読むか。put_first = PUT を全通貨ぶん先に聞く(そうでなければ通貨ごとに CALL → PUT)
Spec = collections.namedtuple("Spec", "name when syms form days offset late put_first")
def _S(name, when, syms, form, days=(0, 1, 2, 3, 4), offset=2, late=WINDOW_MIN, put_first=False): return Spec(name, when, tuple(syms), form, days, offset, late, put_first)
SPECS = [_S("uj00", (15, 0), ("frxUSDJPY",), ("eod",)), _S("night02", (17, 0), ("frxUSDJPY", "frxAUDJPY"), ("eod",)), _S("uj05", (20, 0), ("frxUSDJPY",), ("eod",)),
         # 追記295: 期間固定の形(1h/4h は直前の値動きで倍率が傾かない)が脚の時刻でも同じ倍率かを確かめる。3 つ目 = 条件判定用の前の値(分前)
         _S("uj00_fix", (15, 0), ("frxUSDJPY",), ("min", 360, 240)), _S("night02_fix", (17, 0), ("frxUSDJPY", "frxAUDJPY"), ("min", 240, 240)), _S("uj05_fix", (20, 0), ("frxUSDJPY",), ("min", 60, 240)),
         _S("ea08", (23, 0), ("frxEURAUD",), ("eod",)),
         # Q223 の門: 00:54:50〜00:55:10 UTC の最初の提示で 16 分の PUT を 4 通貨。だから 16 分を先頭に置き、PUT を先に聞く。15 分(今までの nakane)と 20 分も記録する
         _S("nakane16", (0, 55), JPY4, ("min", 16, 25), offset=0, put_first=True), _S("nakane", (0, 55), JPY4, ("min", 15), offset=0, put_first=True), _S("nakane20", (0, 55), JPY4, ("min", 20, 25), offset=0, put_first=True),
         _S("fix_pre_s", pre_s_hm, FIX4, ("min", 60)), _S("fix_pre_w", pre_w_hm, FIX4, ("min", 60)),
         _S("fix_post_w", (16, 0), FIX4 + ("frxUSDJPY",), ("min", 60))]
# ロールの夜(追補407 の残りの候補): 240 分と 330 分を全通貨で先に、次に 360 分と 480 分。late = 8 は、夏に 20:00 の起動(uj05)がロールを拾わないため
SPECS += [_S("roll%d" % m, roll_hm, ROLL8, ("min", m, 240), days=(0, 1, 2, 3), late=8) for m in (240, 330, 360, 480)]
SPECS += [_S("long%d" % m, (7, 0), JPY4, ("min", m, 240)) for m in (330, 360)]   # 5 時間超の契約の提示(記録だけ)
SPECS += [_S("after330", (0, 55), JPY4, ("min", 330), offset=5, put_first=True)]   # Q290: 仲値の直後(09:55:05 JST)の 330 分(記録だけ)
OPT_IN = ("after330",)   # --only で名前を挙げた時(と --all の時)だけ読む形。同じ時刻の門の読み取り(nakane16 など)に混ざって遅らせないように、別の起動で読む
COLS = ["t_utc", "spec", "symbol", "contract_type", "expiry_utc", "minutes_to_expiry", "stake", "payout", "ratio", "spot", "max_payout", "min_stake", "error", "ref_min_ago", "ref_spot"]   # ref = 条件の判定に使う前の値(夜の脚は 4 時間前、仲値は 25 分前 = 09:30 JST)

Due = collections.namedtuple("Due", "name syms form target spec")     # target = その日の定刻(--all の時は None)
Item = collections.namedtuple("Item", "spec sym ct form anchor")      # 1 つの提示。anchor = 前の値を数える元の時刻(定刻。--all の時は起動の時刻)

def next_eod(now):
    e = now.replace(hour=21, minute=0, second=0, microsecond=0)
    return e if (e - now).total_seconds() > 900 else e + dt.timedelta(days=1)

def target_of(spec, day):
    """その UTC の日付の定刻。その日に無い形(曜日・夏冬)は None。"""
    if day.weekday() not in spec.days: return None
    hm = spec.when(day) if callable(spec.when) else spec.when
    return dt.datetime(day.year, day.month, day.day, hm[0], hm[1], tzinfo=UTC) if hm else None

def due_specs(now, window_min=WINDOW_MIN, all_=False, only=None):
    """今読む形。定刻の window_min 分前 〜 min(window_min, late) 分後に入っているもの。all_ なら全部。OPT_IN の形は、only に名前がある時だけ。"""
    out = []
    for sp in SPECS:
        if all_: out.append(Due(sp.name, sp.syms, sp.form, None, sp)); continue
        if sp.name in OPT_IN and sp.name not in (only or ()): continue
        t = target_of(sp, now.date())
        if t is not None and -window_min * 60 <= (now - t).total_seconds() <= min(window_min, sp.late) * 60: out.append(Due(sp.name, sp.syms, sp.form, t, sp))
    return out

def read_time(due, now, wait):
    """読む時刻。--wait で 定刻 + offset 秒 がまだ先ならその時刻、それ以外は今すぐ。"""
    if wait and due.target is not None:
        t = due.target + dt.timedelta(seconds=due.spec.offset)
        if t > now: return t
    return now

def items_of(due, now):
    """1 つの形の提示を、聞く順に並べる。"""
    pairs = [(s, c) for c in ("PUT", "CALL") for s in due.syms] if due.spec.put_first else [(s, c) for s in due.syms for c in ("CALL", "PUT")]
    return [Item(due.name, s, c, due.form, due.target or now) for s, c in pairs]

def req_key(it): return (it.sym, it.ct) + tuple(it.form[:2])   # 同じ中身の依頼を見分ける鍵(通貨・向き・長さ)

def plan(now, wait=False, all_=False, only=None, syms=None, cap=MAX_PROPOSALS, window_min=WINDOW_MIN):
    """読む予定 = [(読む時刻, [Item, ...]), ...] を時刻の順で返す。上限 cap を超える依頼は落とす(同じ依頼の 2 つ目は数えない)。"""
    groups = {}
    for d in due_specs(now, window_min, all_, only):
        if only and d.name not in only: continue
        groups.setdefault(read_time(d, now, wait and not all_), []).extend(it for it in items_of(d, now) if not syms or it.sym in syms)
    out = []; n = 0
    for t in sorted(groups):
        seen = set(); keep = []
        for it in groups[t]:
            k = req_key(it)
            if k not in seen:
                if n >= cap: continue
                seen.add(k); n += 1
            keep.append(it)
        if keep: out.append((t, keep))
    return out

def n_requests(groups): return sum(len({req_key(it) for it in items}) for _, items in groups)

def body_for(sym, ct, form, now):
    b = {"proposal": 1, "amount": STAKE, "basis": "stake", "contract_type": ct, "currency": "USD", "underlying_symbol": sym}
    if form[0] == "eod": b["date_expiry"] = int(next_eod(now).timestamp())
    else: b["duration"] = form[1]; b["duration_unit"] = "m"
    return b

def ref_minutes(form): return 240 if form[0] == "eod" else (form[2] if len(form) > 2 else (25 if form[1] == 15 else None))

def ref_key(it):
    """前の値の依頼 = (通貨, 時刻の秒)。要らない形は None。"""
    rm = ref_minutes(it.form); return (it.sym, int(it.anchor.timestamp()) - rm * 60) if rm else None

def ref_price(resp, end):
    """ticks_history の返事 → (前の値, 画面に出す注意)。返ってきた値の時刻が、聞いた時刻 end(秒)より後なら使わない(値は空)。
    2026-12-28 の実地の確かめ(USDJPY): 同じ日の 25 分前・40 分前・4 時間前・6 時間前・17 時間前(00:30:00)は、聞いた秒の値が返った。
    24 時間前(日曜で休みの時刻)・3 日前・4 日前は、断りも無く「今の値」が返った。だから時刻を必ず確かめる。"""
    err = (resp or {}).get("error"); h = (resp or {}).get("history") or {}; p = h.get("prices") or []; t = h.get("times") or []
    if not p: return "", ("断り %s" % (err.get("code") or err.get("message") or "")[:60] if isinstance(err, dict) else "")
    try: late = int(t[-1]) - int(end)
    except (IndexError, TypeError, ValueError): return "", "時刻の無い値が返ったので使わない"
    if late > 0: return "", "聞いた時刻より %d 秒後の値が返ったので使わない" % late
    return p[-1], ("聞いた時刻の %d 秒前の値(その間に値が無い)" % -late if -late > REF_STALE_S else "")

def pace_wait(sent, now_ts, per_min=PER_MIN, span=60.0):
    """次の proposal を出す前に待つ秒数。どの span 秒にも per_min 回までに収める。sent = これまでに出した時刻(秒)。"""
    recent = [t for t in sent if now_ts - t < span]
    return 0.0 if len(recent) < per_min else max(0.0, recent[-per_min] + span - now_ts)

def row_for(now, spec, sym, ct, resp):
    p = (resp or {}).get("proposal"); err = (resp or {}).get("error")
    if not p: return [now.strftime("%Y-%m-%d %H:%M:%S"), spec, sym, ct, "", "", STAKE, "", "", "", "", "", (json.dumps(err, ensure_ascii=False)[:160] if err else "no response")]
    exp = p.get("date_expiry"); vp = p.get("validation_params") or {}; pay = p.get("payout")
    try: ratio = round(float(pay) / float(p["ask_price"]), 4) if pay and p.get("ask_price") else ""
    except (TypeError, ValueError): ratio = ""
    return [now.strftime("%Y-%m-%d %H:%M:%S"), spec, sym, ct, dt.datetime.fromtimestamp(exp, UTC).strftime("%Y-%m-%d %H:%M") if exp else "",
            round((exp - now.timestamp()) / 60) if exp else "", p.get("ask_price"), pay, ratio, p.get("spot"),
            (vp.get("payout") or {}).get("max", ""), (vp.get("stake") or {}).get("min", ""), ""]

def clock_note(gaps):
    """受け取った時刻 − Deriv の提示の時刻(date_start。秒は切り捨て)。ふつうは 0〜2 秒。外れていたら、この機械の時計か返事の遅れを疑う。"""
    lo, hi = min(gaps), max(gaps)
    return "時計の確かめ: 受け取った時刻 − Deriv の提示の時刻 = %+.1f〜%+.1f 秒(%d 本)%s" % (lo, hi, len(gaps), "" if -2 <= lo and hi <= 5 else " ← ずれが大きい。t_utc をそのまま信じない")

def plan_lines(groups):
    out = []
    for t, items in groups:
        seen = set()
        for it in items:
            k = req_key(it); rk = ref_key(it)
            out.append("%s %s %s %s %s%s%s" % (t.strftime("%Y-%m-%d %H:%M:%S"), it.spec, it.sym, it.ct, "eod" if it.form[0] == "eod" else "%dm" % it.form[1],
                                             " ref=" + dt.datetime.fromtimestamp(rk[1], UTC).strftime("%Y-%m-%d %H:%M:%S") if rk else "", " (同じ依頼の写し)" if k in seen else ""))
            seen.add(k)
    return out

async def call(ws, body, rid, timeout=TIMEOUT_S):
    """依頼を 1 つ出して、その返事を返す。req_id の違う返事(前の依頼の遅れた返事)は捨てる。"""
    loop = asyncio.get_running_loop(); end = loop.time() + timeout
    await ws.send(json.dumps(dict(body, req_id=rid)))
    while True:
        msg = json.loads(await asyncio.wait_for(ws.recv(), max(0.01, end - loop.time())))
        if msg.get("req_id") in (None, rid): return msg

async def sleep_until(t, now_fn, sleep):
    while True:
        w = (t - now_fn()).total_seconds()
        if w <= 0: return
        await sleep(min(w, 20))

async def open_ws(connect, now_fn, sleep, until=None, pause=2.0):
    """接続する。失敗したら pause 秒おいてやり直す。やり直しは少なくとも 1 回。until(読む時刻)より前なら、その時刻まで続ける。"""
    retried = False
    while True:
        try: return await connect()
        except Exception:
            if retried and (until is None or now_fn() >= until): raise
            retried = True; await sleep(pause)

async def shut(ws):
    """接続を閉じる。相手が黙っていても CLOSE_WAIT_S 秒より長くは待たない。"""
    try: await asyncio.wait_for(ws.close(), CLOSE_WAIT_S)
    except Exception: pass

def drop(ws, state):
    """使わなくなった接続を、待たずに閉じ始める(閉じ終わるのを待つと、つなぎ直しが遅れる)。read_group の終わりでまとめて待つ。"""
    state.setdefault("closing", []).append(asyncio.ensure_future(shut(ws)))

async def read_group(read_at, items, rows, state, connect, now_fn=None, sleep=None):
    """1 つの読む時刻のまとまりを読み、rows に 15 列の行を足す。
    流れ: 読む時刻の PRECONNECT_S 秒前に接続 → 前の値を、読む時刻の約 10 秒前までの間に均して聞く(接続を黙らせない・つながっているかの確かめ。最後の 1 つの返事待ちも REF_MARGIN_S 秒前までに終わる)→ 読む時刻ちょうどから提示を順に聞く → 残りの前の値。
    すぐ読む時(読む時刻 = 今)は、接続 → 提示 → 前の値 の順になる。
    つなぎ直しは、読む時刻の前に 1 回(前の値の返事が PREFETCH_TIMEOUT_S 秒来ない・切れていた)と、提示の途中に 1 回(切れていた)まで。その時に返事を受け取れなかった依頼 1 つだけを出し直す。
    読む時刻の前のつなぎ直しは、古い接続を閉じ終わるのを待たない。新しい接続が読む時刻の SWAP_MARGIN_S 秒前までに開かなければ、乗り換えずに今の接続で定刻に出す。
    断られた依頼・返事が遅いだけの提示(TIMEOUT_S 秒待つ)は出し直さない。
    state = {"rid": 依頼の通し番号, "sent": proposal を出した時刻, "refs": {(通貨, 秒): 前の値}, "gaps": 時計の確かめ用}(起動の間じゅう持ち回る)。"closing" は閉じている途中の古い接続(このまとまりの間だけ)。"""
    now_fn = now_fn or (lambda: dt.datetime.now(UTC)); sleep = sleep or asyncio.sleep
    refs = state["refs"]; fails = 0; redone = False; pre = False; base = len(rows); rkeys = []; need = []
    for it in items:
        k = ref_key(it)
        if k and k not in refs and k not in need: need.append(k)
    await sleep_until(read_at - dt.timedelta(seconds=PRECONNECT_S if need else PRECONNECT_NOREF_S), now_fn, sleep)
    ws = await open_ws(connect, now_fn, sleep, read_at)
    async def ask(body, timeout=TIMEOUT_S):
        state["rid"] += 1; return await call(ws, body, state["rid"], timeout)
    async def ask_ref(k, timeout=TIMEOUT_S):
        refs[k] = ""   # 聞いた印(読む時刻の前のつなぎ直しの 1 つを除き、聞き直さない)
        h = await ask({"ticks_history": k[0], "end": str(k[1]), "count": 1, "style": "ticks"}, timeout)
        refs[k], note = ref_price(h, k[1])
        if note: print("前の値 %s(%s UTC): %s" % (k[0], dt.datetime.fromtimestamp(k[1], UTC).strftime("%m-%d %H:%M:%S"), note), file=sys.stderr, flush=True)
    async def swap():
        """読む時刻の前のつなぎ直し。新しい接続が期限(読む時刻の SWAP_MARGIN_S 秒前)までに開いたら乗り換えて True。開かなければ今の接続のまま False。"""
        nonlocal ws
        end = read_at - dt.timedelta(seconds=SWAP_MARGIN_S)
        while True:
            left = (end - now_fn()).total_seconds()
            if left <= 0: return False
            try: new = await asyncio.wait_for(connect(), left)   # 開くのが遅い接続を、期限を越えて待たない
            except Exception: await sleep(max(0.0, min(1.0, (end - now_fn()).total_seconds()))); continue   # 期限を越えて待たない(次の回で left <= 0 なら終わり)
            drop(ws, state); ws = new; return True
    async def ask_quote(it):
        nonlocal ws, redone
        for again in (False, True):
            ts = now_fn().timestamp(); w = max(pace_wait(state["sent"], ts), state.get("hold", 0) - ts)
            if w > 0: await sleep(w)
            state["sent"].append(now_fn().timestamp())
            try: resp = await ask(body_for(it.sym, it.ct, it.form, now_fn()))
            except asyncio.TimeoutError: raise
            except Exception:   # 接続が切れていた時だけ(返事は受け取っていない): まとまりごとに 1 回だけつなぎ直して、同じ依頼を出し直す
                if again or redone: raise
                redone = True; print("接続が切れたので、つなぎ直す(提示の途中)", file=sys.stderr, flush=True); drop(ws, state); ws = await open_ws(connect, now_fn, sleep); continue
            err = resp.get("error")
            if isinstance(err, dict) and err.get("code") == "RateLimit" and state.get("backoffs", 0) < MAX_BACKOFFS:   # 回数の制限に当たった: 少し待ってから次へ
                state["backoffs"] = state.get("backoffs", 0) + 1; state["hold"] = now_fn().timestamp() + RATE_BACKOFF_S
            return resp
    try:
        while need:   # 読む時刻より前: 前の値(過去の時刻のもの)を、残りの時間に均して聞く。最後の 1 つは読む時刻の REF_MARGIN_S + PREFETCH_TIMEOUT_S 秒前(= 10 秒前)に出す
            room = (read_at - now_fn()).total_seconds() - REF_MARGIN_S - PREFETCH_TIMEOUT_S   # 次の 1 つを出してよい残りの秒数(返事待ちの分を先に引く)
            if room < 0 or need[0][1] > now_fn().timestamp(): break
            if room > 0: await sleep(room / len(need))
            k = need.pop(0)
            try: await ask_ref(k, PREFETCH_TIMEOUT_S)
            except Exception:   # 返事が来ない・切れていた: 読む時刻の前に 1 回だけつなぎ直し、新しい接続で続ける。この 1 つは最後にもう 1 回だけ聞く
                if pre: break
                pre = True; refs.pop(k, None); need.append(k); print("前の値の返事が無いので、つなぎ直す(読む時刻の前)", file=sys.stderr, flush=True)
                if not await swap(): print("新しい接続が間に合わないので、今の接続のまま読む", file=sys.stderr, flush=True); break
        await sleep_until(read_at, now_fn, sleep)
        got = {}
        for it in items:
            k = req_key(it)
            if k not in got:   # 同じ中身の依頼は 1 度だけ出し、返事を使い回す
                if fails >= MAX_FAILS: got[k] = (now_fn(), {"error": {"message": "skipped: %d requests in a row got no reply" % MAX_FAILS}})
                else:
                    try: resp = await ask_quote(it); fails = 0
                    except Exception as e: resp = {"error": {"message": repr(e)[:120]}}; fails += 1
                    got[k] = (now_fn(), resp); ds = (resp.get("proposal") or {}).get("date_start")
                    if ds: state.setdefault("gaps", []).append(got[k][0].timestamp() - ds)   # 時計の確かめ用(受け取った時刻 − Deriv の提示の時刻)
            rkeys.append(ref_key(it)); rows.append(row_for(got[k][0], it.spec, it.sym, it.ct, got[k][1]) + [ref_minutes(it.form) or "", ""])
        for k in need:   # 残りの前の値(過去の時刻の値なので、提示の後に聞いても同じ)
            if fails >= MAX_FAILS: break
            try: await ask_ref(k); fails = 0
            except Exception: fails += 1
    finally:
        for i, k in enumerate(rkeys):
            if k: rows[base + i][14] = refs.get(k, "")
        await shut(ws)
        old = state.pop("closing", None)
        if old: await asyncio.gather(*old, return_exceptions=True)   # 閉じている途中の古い接続(どれも CLOSE_WAIT_S 秒以内に終わる)

def connector():
    import websockets
    ca = os.environ.get("SSL_CERT_FILE"); ctx = ssl.create_default_context(cafile=ca) if ca and os.path.exists(ca) else ssl.create_default_context()
    return lambda: websockets.connect(URL, ssl=ctx, open_timeout=OPEN_TIMEOUT_S, close_timeout=CLOSE_TIMEOUT_S)

def out_path():
    out = os.environ.get("DERIV_OUT") or HERE   # 公開の提示だけの記録(口座・金額の情報は含まない)なので、検証のフォルダに置く
    os.makedirs(out, exist_ok=True); return os.path.join(out, "deriv_quotes.csv")

def append_rows(rows):
    p = out_path(); new = not os.path.exists(p)
    with open(p, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(COLS)
        w.writerows(rows)

def parse_args(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Deriv の公開の提示を記録する(発注しない)")
    ap.add_argument("--all", action="store_true", help="時刻に関係なく全部の形を今すぐ読む(確認用。--wait は効かない)")
    ap.add_argument("--wait", action="store_true", help="定刻より前(12 分以内)に起動した時、定刻まで待ってから読む")
    ap.add_argument("--only", default="", help="読む形の名前(カンマ区切り。例 roll240,roll330)")
    ap.add_argument("--sym", default="", help="読む通貨(カンマ区切り。確認用。例 frxUSDJPY,frxUSDMXN)")
    ap.add_argument("--max", type=int, default=MAX_PROPOSALS, help="proposal の上限(確認用。%d より大きくはならない)" % MAX_PROPOSALS)
    ap.add_argument("--plan", action="store_true", help="読む予定を出すだけ(接続しない・記録しない)")
    ap.add_argument("--at", default="", help="--plan の時だけ: この UTC の時刻に起動したとして予定を出す(例 \"2027-03-15 19:42\")")
    a = ap.parse_args(argv)
    a.only = [x for x in a.only.split(",") if x]; a.sym = [x for x in a.sym.split(",") if x]; a.max = max(0, min(a.max, MAX_PROPOSALS))
    bad = [x for x in a.only if x not in [sp.name for sp in SPECS]]
    if bad: ap.error("--only に知らない名前: " + ",".join(bad))
    if a.at and not a.plan: ap.error("--at は --plan と一緒の時だけ(にせの時刻では記録しない)")
    if a.at:
        try: a.at = dt.datetime.strptime(a.at + ":00" if len(a.at) == 16 else a.at, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
        except ValueError: ap.error("--at は \"YYYY-MM-DD HH:MM\" か \"YYYY-MM-DD HH:MM:SS\"(UTC)")
    return a

def main(argv=None, connect=None, now=None, clock=None):
    """connect・now・clock は確かめ用(ふだんは渡さない。コマンドからは渡せない)。now = 予定を作る時だけの起動の時刻。clock = 時計の代わりの関数(予定も、待ちも、行の時刻も、これで進む)。"""
    clock = clock or (lambda: dt.datetime.now(UTC))
    a = parse_args(sys.argv[1:] if argv is None else list(argv)); now = a.at or now or clock()
    kw = dict(wait=a.wait, all_=a.all, only=a.only, syms=a.sym)
    groups = plan(now, cap=a.max, **kw); cut = n_requests(plan(now, cap=10 ** 9, **kw)) - n_requests(groups)
    if a.plan:
        print("\n".join(plan_lines(groups)) if groups else "(この時刻に読む形は無い)")
        print("# 起動 %s UTC、proposal %d 回%s" % (now.strftime("%Y-%m-%d %H:%M:%S"), n_requests(groups), "(上限で落ちる %d 回)" % cut if cut else "")); return 0
    if not groups: print("今の時刻に読む形は無い(土日・定刻の 12 分前より前か後・その日に無い形)", file=sys.stderr); return 0
    if cut: print("上限 %d 回を超える %d 回ぶんは読まない" % (a.max, cut), file=sys.stderr)
    state = {"rid": 0, "sent": [], "refs": {}, "gaps": []}; connect = connect or connector()
    for read_at, items in groups:
        w = (read_at - clock()).total_seconds()
        if w > 1: print("%s UTC まで待つ(%d 秒。%s)" % (read_at.strftime("%H:%M:%S"), w, ",".join(dict.fromkeys(it.spec for it in items))), file=sys.stderr, flush=True)
        rows = []
        try: asyncio.run(read_group(read_at, items, rows, state, connect, now_fn=clock))
        except Exception as e: rows.append([clock().strftime("%Y-%m-%d %H:%M:%S"), "connect", "", "", "", "", STAKE, "", "", "", "", "", repr(e)[:160], "", ""])
        finally:   # 途中で止められても、読めた行は残す
            if rows: append_rows(rows)
            for r in rows: print(",".join(str(x) for x in r), flush=True)
        gaps, state["gaps"] = state["gaps"], []
        print("読んだ行 %d(提示あり %d・断りや返事なし %d)" % (len(rows), sum(1 for r in rows if r[8] != ""), sum(1 for r in rows if r[8] == "")), file=sys.stderr, flush=True)
        if gaps: print(clock_note(gaps), file=sys.stderr, flush=True)
    return 0

def keep_rows_on_stop():
    """外から止められた時(SIGTERM・SIGHUP)も finally を通す(それまでに読めた行を CSV に残すため)。"""
    import signal
    def stop(signum, frame): raise SystemExit(128 + signum)
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name): signal.signal(getattr(signal, name), stop)

if __name__ == "__main__": keep_rows_on_stop(); sys.exit(main())
