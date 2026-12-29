"""ロンドン 16 時の値決めの時刻 T に、Deriv の 15 分・16 分・60 分の上がる・下がるの倍率を上下とも読み、判定に要る値と一緒に記録する(発注しない。鍵も要らない。公開の配信を読むだけ)。
もとは Q191(追補372・373): 値決めの直後 15 分の逆張りが、倍率の上下の差で消えるかどうかを見る記録。今は次の 2 つの登録が同じ csv を読む。
  (A) AUDNZD の 16 分の逆張りの前向きの記録(追補409 の Q228。合否の元の欄 = fix_utc・note・px_m60・px_fix・px_p16・call16・put16・q16_start・px_e16・px_x16)
  (B) Q224 の門(月末の日 = その月の月〜金の最後の日。EURUSD・GBPUSD・AUDUSD・USDCHF・USDJPY の call60・put60。note が空の行だけ。読んだ時刻の窓は t_utc で見る)
記録: deriv_fix_quotes.csv に、1 つの値決め × 1 通貨で 1 行。前からある 21 列は、名前も順番も意味も同じ。後ろに 9 列を足した。
  px_m60・px_fix・px_p15・px_p16・px_p60 = T − 60 分・T・T + 15・16・60 分の、その時刻かその前の最後のティック(ticks_history を end = その時刻・count = 1 で読む)
  call15 〜 put60 = 提示の 払い戻し ÷ 賭け金。向き・逆張り側の倍率・勝ち負け(pre_dir・fade_*)は、上の元の欄から出した写し
  q16_start = 逆張り側の 16 分の提示の date_start(UTC の秒 = 提示を読んだ時刻。値が読めず向きが出なかった行と、動きなしの行は CALL のもの)
  px_e16 = q16_start より後の最初のティック(20 秒まで)。px_x16 = q16_start + 960 秒かその前の最後のティック。fade_win16r = px_e16 → px_x16 で見た勝ち負け(同値は負け)
  age_m60・age_fix・age_p16 = その値のティックが、頼んだ時刻より何秒古いか(ふだんは 0)
  err = 提示が返らなかった欄と理由(欄:エラー名/断られた項目。後の読み直しで値が入っても残す)。t_utc = その行で最初に返った提示の時刻(date_start。UTC)
守ること:
  1. いったん値の入った欄は、どの起動も書き換えない(空の欄に書くだけ。同じ値決めの 2 回目の起動・--fill・同時に動いた 2 つの起動でも同じ)
  2. 返事は req_id が同じものだけを使う。ティックは、時刻が頼んだ時刻より後なら捨てる(公開の履歴は、約 1 日より古い時刻を頼むと、断らずに「今のティック」を返す)。
     配信が遅れて、頼んだ時刻まで届いていない時は、途中の値を書かずに空のままにする(同じ日の後の回か --fill が、その秒の値を読む)
  3. 待ち合わせは Deriv の時計(time)で行う。T の LEAD_S 秒前につなぎ、T + 2 秒に AUDNZD の 16 分から読む。手元の時計が進んでいても遅れていても、読む秒は変わらない
  4. 切れた・返事が来ない時は、つなぎ直して、済んでいない依頼だけを続ける(1 つの依頼は 2 回まで)。提示に 1 つも返事が無い通貨の行は書かない(「提示なし」と「記録なし」を混ぜないため)
  5. csv は、読み直して足した全部を別の名前で書いてから置き換える(途中で止まっても元の csv は壊れない)。csv が読めない・書けない時は、この回の行だけを .rescue_日時.csv に残す
     (csv を直した後に、このフォルダで戻す: python3 -B -c "import deriv_fix_quotes as M; M.save(M.load(M.OUT + '.rescue_日時.csv'))"。無い行と空の欄だけが入る)
  6. 画面には、倍率(16 分・60 分)・提示の遅れの秒(16 分は CALL・PUT の順)・数・エラー名だけを出す(値・向き・勝ち負けは出さない。15 分の倍率は直前の動きの向きで傾くので出さない)
使い方(SSL_CERT_FILE は、無ければ /root/.ccr/ca-bundle.crt を使う。書き出し先は DERIV_FIX_OUT で変えられる):
  python3 -B deriv_fix_quotes.py          毎日の記録。T の 40 分前 〜 30 秒後に起動する(15 分前がよい)。終わるのは T + 60 分過ぎ(空きが残った時だけ T + 67 分まで)。土日は動かない
                                          月末の日だけは T + 9 分までの起動も受け、(B) の 5 通貨の 60 分だけを読む((A) の行は作らない)
  python3 -B deriv_fix_quotes.py --fill   当日(UTC)の値決めの、空の値だけを同じ秒のティックで埋める(T + 61 分から)。値の入った行にだけ note に fill と書く。倍率と q16_start には触らない
                                          月末の日は (B) の 5 通貨の行に触らない(note が空でなくなると (B) で数えられないため)
  python3 -B deriv_fix_quotes.py --now    試し。今の分を値決めに見立てて 1 回読む(note = test。値決めの分には動かない)
                                          21:00〜23:59 UTC は、Deriv が 5 時間未満の為替を売らないので、倍率は全部断られる(2026-12-28 23:02 に確認。err に duration と残る)
  終わりの番号: 0 = AUDNZD の行がある / 1 = 対象外の時刻(何も書かない)/ 2 = AUDNZD の行が書けなかった・使い方の間違い・部品が無い
"""
import asyncio, contextlib, csv, datetime as dt, importlib.util, json, os, ssl, sys, time
try: import fcntl
except ImportError: fcntl = None   # Windows には無い(その時は、ほかの起動と重ならない前提で書く)
URL = "wss://api.derivws.com/trading/v1/options/ws/public"; UTC = dt.timezone.utc
SYMS = ("frxAUDNZD", "frxEURNZD", "frxAUDUSD", "frxUSDJPY"); SYMS60 = ("frxEURUSD", "frxGBPUSD", "frxUSDCHF")   # SYMS60 は 60 分の倍率だけ
GATE = SYMS60 + ("frxAUDUSD", "frxUSDJPY")   # Q224 の門の 5 通貨
OUT = os.environ.get("DERIV_FIX_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "deriv_fix_quotes.csv")
COLS = ["fix_utc", "symbol", "px_m60", "px_fix", "pre_dir", "call15", "put15", "call60", "put60", "fade_side", "fade_payout15", "px_p15", "fade_win15", "px_p60", "fade_win60", "note", "call16", "put16", "fade_payout16", "px_p16", "fade_win16",
        "q16_start", "px_e16", "px_x16", "fade_win16r", "age_m60", "age_fix", "age_p16", "err", "t_utc"]   # 前の 21 列は変えない。足す時は後ろに
AGE = {"px_m60": "age_m60", "px_fix": "age_fix", "px_p16": "age_p16"}
EARLY_S, LATE_S = 2400, 30   # 起動を受ける幅: T の 40 分前 〜 30 秒後(40 + 67 分なので、2 時間の制限に収まる)
LEAD_S, READ_S = 45, 2       # T の何秒前につなぐか / Deriv の時計で T の何秒後に最初の提示を読むか
QUOTE_S, GATE_S = 60, 540    # 提示を読むのは T + 60 秒まで。月末の日の門の 60 分だけは T + 540 秒まで(門の窓はロンドン 16:00:00〜16:09:59)
ROUNDS = (15, 16, 17, 60, 62, 65)   # 判定の値を読む時刻(T + 分 + 6 秒)。17 = 現実の建て(提示の時刻 + 960 秒)の回。62・65 は空きが残った時だけ
RID = [0]; TOLD = []; DIFF = [-9e9, 9e9, 0]    # 依頼の通し番号 / 知らせた別ファイルの名前 / 「手元の時計 − Deriv の時計」がある範囲(秒)と、測った回数

class RateLimit(Exception): pass    # 回数の制限の断り。こちらの都合なので「Deriv が断った」とは別に扱う
def clock(): return time.time()     # 手元の時計
def now():
    """Deriv の時計に合わせた今(秒)。差の範囲に 0 が入っていれば、手元の時計のまま。"""
    return clock() - (0 if DIFF[0] <= 0 <= DIFF[1] else (DIFF[0] + DIFF[1]) / 2)
def utc(t): return dt.datetime.fromtimestamp(t, UTC)
def say(*a, err=False):
    """画面に出す。出せなくても(画面を読む側が先に終わった、など)記録は止めない。"""
    try: print(*a, file=sys.stderr if err else sys.stdout, flush=True)
    except (OSError, ValueError): pass
def doze(s): time.sleep(s)
async def nap(s): await asyncio.sleep(max(0, s))
def wait_until(t):
    """t(秒)まで待つ。長く寝ずに 15 秒ごとに時計を見直す(待つ間に時計が直されたり、機械が止められたりしても遅れないため)。"""
    while t > now(): doze(min(15, max(0.01, t - now())))
def no(v): return v is None or v == ""
def london_fix_utc(day):
    ls = lambda m: max(dt.date(day.year, m, x) for x in range(25, 32) if dt.date(day.year, m, x).weekday() == 6)
    return dt.datetime(day.year, day.month, day.day, 15 if ls(3) <= day < ls(10) else 16, tzinfo=UTC)
def month_end(day):
    """その月の、月〜金の最後の日か(Q224 の月末の日。休業日は見ない)。"""
    return day.weekday() < 5 and (day + dt.timedelta(days=1 if day.weekday() < 4 else 3)).month != day.month

# ---------- Deriv に聞く ----------
def connect():
    import websockets
    ca = os.environ.get("SSL_CERT_FILE") or "/root/.ccr/ca-bundle.crt"
    return websockets.connect(URL, ssl=ssl.create_default_context(cafile=ca if os.path.exists(ca) else None), open_timeout=6, close_timeout=1)
async def call(ws, q, timeout=8):
    """依頼を 1 つ送り、その返事を返す。req_id の違う返事と、関係のない知らせは捨てる。全部で timeout 秒待っても来なければ例外。"""
    RID[0] += 1; rid = RID[0]; end = time.monotonic() + timeout; await ws.send(json.dumps(dict(q, req_id=rid)))
    while True:
        left = end - time.monotonic()
        if left <= 0: raise asyncio.TimeoutError()
        r = json.loads(await asyncio.wait_for(ws.recv(), left)); got = r.get("req_id", (r.get("echo_req") or {}).get("req_id"))
        if got != rid and not (got is None and r.get("error")): continue
        if (r.get("error") or {}).get("code") == "RateLimit": raise RateLimit()
        return r
def sync(a, s, b):
    """手元の時計で a に頼み、b に受け取った返事が Deriv の時計で s(秒。端数は切り捨て)だった → 差の範囲を狭める。"""
    lo, hi = max(DIFF[0], a - s - 1), min(DIFF[1], b - s); DIFF[:] = [lo, hi, DIFF[2] + 1] if lo <= hi else [a - s - 1, b - s, 1]   # 前の範囲と合わない = 手元の時計が途中で直された。測り直す
async def server_time(ws): a = clock(); s = int((await call(ws, {"time": 1}, 3))["time"]); sync(a, s, clock()); return s
async def wait_server(ws, t, use=True):
    """Deriv の時計が t(秒)になるまで待つ。8 秒より長くは黙らない(切れた接続に T より前に気づくため)。use = False は Deriv の時計が読めない時で、手元の時計で待つ。"""
    while use:
        s = await server_time(ws)
        if s >= t: return
        await nap(min(8, max(0.25, t - s - 1)))
    await nap(t + 0.3 - now())
def history(r):
    """履歴の返事 = [(時刻, 値), ...]。時刻と値の数が違う・時刻が順でない返事は、どの値がどの秒のものか分からないので、無かったことにする。"""
    h = r.get("history") or {}
    try: t = [int(x) for x in h["times"]]; p = [float(x) for x in h["prices"]]
    except (KeyError, TypeError, ValueError): return []
    return list(zip(t, p)) if len(t) == len(p) and t == sorted(t) else []
async def tick_at(ws, sym, e, timeout=8):
    """時刻 e(秒)かその前の最後のティック = (値, e − ティックの時刻)。読めなければ (None, None)。頼んだ時刻より後のティックは捨てる(古い時刻を頼むと、今のティックが黙って返る)。
    e の秒のティックが無い時は、その秒に無かったのか、配信が遅れているのかを、いちばん新しいティックの時刻で見分ける。e を過ぎていれば、もう 1 回読んだ値で決まり。
    まだなら 2 秒おきに聞き直し、e + 15 秒まで待っても来なければ空のままにする(後の回が読む。途中の値を残すと、もう直せないため)。"""
    async def last(end):
        h = history(await call(ws, {"ticks_history": sym, "end": end, "count": 1, "style": "ticks"}, timeout)); return h[-1][::-1] if h else (None, None)
    done = False
    for _ in range(9):
        p, t = await last(e)
        if t is None or t > e: break
        if t == e or done: return p, e - t
        n = (await last(max(e + 1, int(now()))))[1]; done = n is not None and n > e
        if not done:
            if now() - e > 15: break
            await nap(2)
    return None, None
async def tick_after(ws, sym, a, b, timeout=8):
    """時刻 a(秒)より後の最初のティックの値(b まで)。返ったティックが a まで届いていない時は、最初のティックか分からないので捨てる。"""
    h = history(await call(ws, {"ticks_history": sym, "end": b, "count": 200, "style": "ticks"}, timeout)); return next((p for x, p in h if a < x <= b), None) if h and h[0][0] <= a else None
async def quote(ws, sym, ct, dur, timeout=8):
    """提示を 1 つ読む = (倍率, date_start, 断られた理由)。理由は「エラー名/断られた項目」(Deriv のエラー名はどの断りも同じなので、項目まで残す)。"""
    a = clock(); r = await call(ws, {"proposal": 1, "amount": 10, "basis": "stake", "contract_type": ct, "currency": "USD", "duration": dur, "duration_unit": "m", "underlying_symbol": sym}, timeout); b = clock(); p = r.get("proposal"); e = r.get("error") or {}; f = e.get("details")
    if not p: return None, None, "/".join(str(x) for x in (e.get("code") or "no_proposal", f.get("field") if isinstance(f, dict) else None) if x).replace(" ", "_")
    try: x, ts = round(float(p["payout"]) / float(p["ask_price"]), 4), int(p["date_start"])
    except (KeyError, TypeError, ValueError, ZeroDivisionError): return None, None, "bad_proposal"
    if not DIFF[2]: sync(a, ts, b)   # time に返事が無かった時は、提示の時刻で手元の時計の狂いを知る
    return x, ts, ""

# ---------- 行と csv ----------
def key(r): return r["fix_utc"], r["symbol"], "test" in (r.get("note") or "")
def S(t): return int(dt.datetime.fromisoformat(t).replace(tzinfo=UTC).timestamp())   # "YYYY-MM-DD HH:MM[:SS]"(UTC)→ 秒
def epoch(r): return S(r["fix_utc"])
def fade(r):
    """逆張りの側。T までの 60 分に上げた = PUT、下げた = CALL、同じか値が無い = None。"""
    if no(r.get("px_m60")) or no(r.get("px_fix")): return None
    a, b = float(r["px_m60"]), float(r["px_fix"]); return None if a == b else "PUT" if b > a else "CALL"
def judge(side, a, b): return int(float(b) > float(a) if side == "CALL" else float(b) < float(a))   # 同値は負け
def derive(r):
    """元の欄から決まる欄(向き・逆張り側の倍率・勝ち負け)のうち、空のものを入れる。"""
    s = fade(r); d = {}
    if not s: return
    d.update(pre_dir="up" if s == "PUT" else "down", fade_side=s, fade_payout15=r.get(s.lower() + "15"), fade_payout16=r.get(s.lower() + "16"))
    for k, a, b in (("fade_win15", "px_fix", "px_p15"), ("fade_win16", "px_fix", "px_p16"), ("fade_win60", "px_fix", "px_p60"), ("fade_win16r", "px_e16", "px_x16")):
        if not no(r.get(a)) and not no(r.get(b)): d[k] = judge(s, r[a], r[b])
    for k, v in d.items():
        if no(r.get(k)) and not no(v): r[k] = str(v)
def add_err(r, w):
    """err に「欄:理由」を 1 つ足す(同じものは足さない)。"""
    if w not in (r.get("err") or "").split(): r["err"] = ((r.get("err") or "") + " " + w).strip()
@contextlib.contextmanager
def locked(path):
    """読み直してから置き換えるまでの間だけ、フォルダに鍵を掛ける(同時に動く --fill などと、書いた欄を消し合わないため)。5 秒待っても空かなければそのまま進む。"""
    d = os.path.dirname(os.path.abspath(path)); os.makedirs(d, exist_ok=True); fd = os.open(d, os.O_RDONLY) if fcntl else None
    try:
        for _ in range(50 if fcntl else 0):
            try: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); break
            except BlockingIOError: time.sleep(0.1)
            except OSError: break   # 鍵の掛けられない置き場所。待っても同じなので、すぐ進む
        yield
    finally:
        if fd is not None: os.close(fd)
def load(path=None):
    """csv の全部の行(文字のまま)。見出しが違う・欄の数が見出しより多い時は例外(知らない欄を黙って落とさないため)。"""
    path = path or OUT
    if not os.path.exists(path) or not os.path.getsize(path): return []
    with open(path, newline="", encoding="utf-8-sig") as f: d = csv.DictReader(f); rows = list(d); head = list(d.fieldnames or [])
    if len(head) < 21 or head != COLS[:len(head)] or any(None in r for r in rows): raise ValueError("csv の見出しか欄の数が違う")
    return rows
def save(rows, mark="", path=None):
    """csv を読み直し、rows の値を「csv の空の欄」にだけ書いて置き換える。無い行は後ろに足す。終わりに rows を csv の中身に合わせる(2 つの起動が重なっても、提示の時刻と建値が食い違わない)。
    mark(--fill の時)= 新しい値の入った行の note に書く印。その時は行を足さない。返すのは新しく値の入った欄の数。"""
    path = path or OUT; n = 0; dirty = False
    with locked(path):
        old = load(path); at = {key(o): o for o in old}   # 同じ鍵の行が 2 つあれば、後ろの行
        for r in rows:
            o = at.get(key(r))
            if o is None:
                if mark: continue
                o = at[key(r)] = dict.fromkeys(COLS, ""); old.append(o)
            new = [k for k in COLS if k != "err" and no(o.get(k)) and not no(r.get(k))]; o.update({k: str(r[k]) for k in new}); n += len(new)
            if new: derive(o)
            if new and mark and mark not in (o.get("note") or ""): o["note"] = ((o.get("note") or "") + " " + mark).strip()
            e = o.get("err") or ""; [add_err(o, w) for w in (r.get("err") or "").split()]; dirty |= bool(new) or e != (o.get("err") or ""); r.update(o)
        if dirty:
            tmp = path + ".tmp"
            try:
                with open(tmp, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows({k: "" if no(o.get(k)) else o[k] for k in COLS} for o in old); f.flush(); os.fsync(f.fileno())
                os.replace(tmp, path)
            finally:
                if os.path.exists(tmp): os.remove(tmp)   # 書けなかった時の書きかけを残さない
    return n
def keep(rows):
    """保存する。csv が読めない・書けない時も読み取りは止めず、この回の行だけを別のファイルに残す(記録の日を落とさないため)。"""
    try: return save(rows)
    except Exception as e:
        p = "%s.rescue_%s.csv" % (OUT, "".join(c for c in rows[0]["fix_utc"] if c.isdigit()))
        if p not in TOLD: TOLD.append(p); say("csv に書けない(%s: %s)。この回の行は %s に残す" % (type(e).__name__, str(e)[:80], p), err=True)
        try: return save(rows, "", p)
        except Exception as e2: say("別のファイルにも書けない", type(e2).__name__, err=True); return 0

# ---------- 依頼を順に動かす ----------
async def drive(jobs, start, stop):
    """jobs = [(行, 欄, 関数), ...] を順に 1 つずつ動かす。Deriv の時計が start(秒)になってから始める。
    切れた・返事が来ない・回数の制限の時は、つなぎ直して同じ依頼から続ける(1 つの依頼は 2 回まで。だめなら飛ばす)。つながらないまま stop(秒)を過ぎたらやめる。"""
    i = tries = dead = limited = 0; mute = 0   # mute = 時計の依頼に返事が無かった回数(2 回で、手元の時計に切り替える)
    while i < len(jobs):
        step = 0
        try:
            async with connect() as ws:
                step = 1; await wait_server(ws, start, mute < 2); step = 2
                while i < len(jobs): await jobs[i][2](ws, tries); i += 1; tries = dead = 0
        except Exception as e:
            if i >= len(jobs): break   # 全部済んだ後の、閉じる時の失敗
            why = type(e).__name__; dead += 1; mute += step == 1; tries += step == 2; say("つなぎ直す(%s。%s %s)" % (why, jobs[i][0]["symbol"], jobs[i][1]), err=True)
            if tries > 1:
                r = jobs[i][0]; i += 1; tries = 0; jobs[i:] = [j for j in jobs[i:] if j[0] is not r] + [j for j in jobs[i:] if j[0] is r]   # 返事の無い通貨の残りは後ろへ回す(ほかの通貨を待たせない)
                if jobs[i - 1][1][:3] in ("cal", "put"): add_err(r, jobs[i - 1][1] + ":" + why)
            if now() > stop: break
            if isinstance(e, RateLimit): limited += 1
            await nap(min(2 ** limited, 30) if isinstance(e, RateLimit) else min(0.2 * dead * dead, 2 if now() < start + 10 else 10))
def ask(r, k, ct, dur, T, limit):
    """提示を 1 つ読んで行に入れる依頼。T(秒)より前の提示は使わず、T まで待って読み直す。limit(秒)を過ぎたら聞かない。"""
    async def job(ws, tries):
        if not no(r.get(k)): return
        if now() > limit: return add_err(r, k + ":late")
        for _ in range(5):
            x, ts, why = await quote(ws, r["symbol"], ct, dur, 8 if tries else 2.5 if dur == 16 else 4)   # 1 回目は短く待つ(ふだんは 0.5 秒で返る。16 分は、つなぎ直しても T + 10 秒に間に合うように)
            if ts is None or ts >= T: break
            await nap(T + 0.5 - ts)
        else: x, ts, why = None, None, "early"
        if ts is not None and ts > limit + 10: return add_err(r, k + ":late")   # 手元の時計が遅れていて、Deriv の時計も読めなかった時
        r["_ok"] = True; r[k] = x
        if why: add_err(r, k + ":" + why)
        if ts and no(r.get("t_utc")): r["t_utc"] = utc(ts).strftime("%Y-%m-%d %H:%M:%S")
        if ts and dur == 16: r["_start"][ct] = ts
    return r, k, job
def price(r, k, e):
    """値を 1 つ読んで行に入れる依頼。px_e16 だけは e − 20 秒より後の最初のティック、ほかは e かその前の最後のティック。"""
    async def job(ws, tries):
        if not no(r.get(k)) or not r.get("_ok", True): return
        t = 8 if tries else 4; p, age = (await tick_after(ws, r["symbol"], e - 20, e, t), None) if k == "px_e16" else await tick_at(ws, r["symbol"], e, t)
        if p is not None: r[k] = p; r.update({AGE[k]: age} if k in AGE else {})
    return r, k, job
def store(r):
    """その通貨の行を保存する依頼。q16_start は最初の保存の時に決め、後からは変えない(後で値が読めて向きが出ても、CALL のもののまま)。"""
    async def job(ws, tries):
        if not r["_ok"]: return
        if "q16_start" not in r: r["q16_start"] = r["_start"].get(fade(r) or "CALL")
        keep([r])
    return r, "save", job
async def snap(fix, syms, rows, test=False, only60=False):
    """T の提示と値を読み、通貨ごとに保存する。rows に、提示に 1 つでも返事のあった行を入れる。AUDNZD は 16 分 → 値 → 保存 の順で、登録の元の欄を先に残す。"""
    T = int(fix.timestamp()); t0 = now() if test else T; last = month_end(fix.date()) and not test; jobs = []; every = []
    for s in syms:
        r = {"fix_utc": fix.strftime("%Y-%m-%d %H:%M"), "symbol": s, "note": "test" if test else "", "_ok": False, "_start": {}}; every.append(r)
        q = {d: [ask(r, c + str(d), c.upper(), d, 0 if test else T, t0 + (GATE_S if last and s in GATE and d == 60 else QUOTE_S)) for c in ("call", "put")] for d in (15, 16, 60)}
        px = [price(r, "px_m60", T - 3600), price(r, "px_fix", T), store(r)]; jobs += q[16] + px + q[15] + q[60] + [store(r)] if s in SYMS and not only60 else q[60] + px
    stop = t0 + (GATE_S if last else QUOTE_S); await drive(jobs, T if test else T + READ_S, stop)
    for w in (15, 45, 90, 120) if last else ():   # 月末の日だけ: 門の 60 分の提示が欠けた通貨を、窓が閉まるまで読み直す
        more = [j for j in jobs if j[0]["symbol"] in GATE and (no(j[0].get("call60")) or no(j[0].get("put60"))) and j[1] not in ("call15", "put15", "call16", "put16")]
        if not more or now() + w > stop: break
        await nap(w); await drive(more, T + READ_S, stop)
    for r in every: await store(r)[2](None, 0)   # 途中でやめた時の残り
    rows += [r for r in every if r["_ok"]]
def gaps(r):
    """まだ空で、もう読める値 = [(欄, 読む時刻の秒), ...]。"""
    T = epoch(r); q = [] if no(r.get("q16_start")) else [("px_e16", int(r["q16_start"]) + 20), ("px_x16", int(r["q16_start"]) + 960)]
    return [(k, e) for k, e in [("px_m60", T - 3600), ("px_fix", T), ("px_p15", T + 900), ("px_p16", T + 960), ("px_p60", T + 3600)] + q if no(r.get(k)) and now() > e + 4]
def refill(rows, mark=""):
    """空の値のうち、もう読めるものを読んで保存する。返すのは、新しく値の入った欄の数。"""
    todo = [(r, k, e) for r in rows for k, e in gaps(r)]
    if not todo: return 0
    asyncio.run(drive([price(*x) for x in todo], max(x[2] for x in todo) + 3, now() + 100)); return save(rows, mark) if mark else keep(rows)

# ---------- 画面と起動 ----------
def clock_note():
    lo, hi, n = DIFF
    return "時計の確かめ: Deriv の時計を読めなかった(手元の時計で動いた)" if not n else "時計の確かめ: 手元の時計 − Deriv の時計 = %+.1f〜%+.1f 秒(%d 回)%s" % (lo, hi, n, "" if lo <= 2 and hi >= -2 else " ← ずれが大きい(待ち合わせは Deriv の時計に合わせた)")
def show(rows):
    for r in rows:
        x = lambda d: "%d 分 CALL %s PUT %s" % (d, r.get("call%d" % d) or "-", r.get("put%d" % d) or "-")
        t = [r["_start"].get(c) for c in ("CALL", "PUT")] if r["_start"] else [None if no(r.get("t_utc")) else S(r["t_utc"])]   # 16 分は上下とも出す(逆張り側だけを出すと、秒の違いから向きの見当が付く)
        say(r["symbol"], *([x(16)] if r["symbol"] in SYMS else []), x(60), "| 提示の遅れ T +", "・".join("-" if y is None else str(y - epoch(r)) for y in t), "秒 | 値", sum(not no(r.get(k)) for k in ("px_m60", "px_fix")), "/ 2 | err", r.get("err") or "なし")
async def peek():
    async with connect() as ws: await server_time(ws)
def fill():
    """当日(UTC)の値決めの行の空の値だけを、毎日の記録と同じ読み方で埋める(前の日のものは、今のティックが返るので読めない)。"""
    try: rows = [r for r in {key(r): r for r in load()}.values() if "test" not in (r.get("note") or "") and utc(epoch(r)).date() == utc(now()).date() and now() > epoch(r) + 3660]
    except Exception as e: say("csv を読めない:", str(e)[:80]); return 2
    part = [r for r in rows if not (month_end(utc(epoch(r)).date()) and r["symbol"] in GATE)]
    try: n = refill(part, "fill")
    except Exception as e: say("csv に書けない(何も変えていない。直してから、もう一度 --fill):", type(e).__name__, str(e)[:80]); return 2
    say("--fill: 当日の行 %d(うち月末の門の行なので触らない %d)、埋めた欄 %d、まだ空の値 %d" % (len(rows), len(rows) - len(part), n, sum(len(gaps(r)) for r in part))); return 0
def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv); test = a == ["--now"]
    if a in (["-h"], ["--help"]): say(__doc__); return 0
    if a not in ([], ["--now"], ["--fill"]): say("使い方: python3 -B deriv_fix_quotes.py [--now | --fill](分からない指定:", *a, ")"); return 2
    if importlib.util.find_spec("websockets") is None: say("websockets が無いので読めない。pip install websockets の後で、もう一度起動する"); return 2   # T まで待ってから気づくのを防ぐ
    if a == ["--fill"]: return fill()
    pick = lambda d: d.replace(second=0, microsecond=0) if test else london_fix_utc(d.date()); fix = pick(utc(now())); w = fix.timestamp() - now()
    if not test and not -LATE_S <= w <= 60:   # まだ間がある(か対象外)なら、Deriv の時計を 1 回読む(手元の時計の狂いで、遅れたり対象外と読み違えたりしないため)
        for k in range(3):
            try: asyncio.run(peek()); break
            except Exception as e: doze(1) if k < 2 else say("起動の時に Deriv につながらない(%s)。時間が来たらもう一度つなぐ" % type(e).__name__, err=True)
        fix = pick(utc(now())); w = fix.timestamp() - now()
    T = fix.timestamp(); fx = fix.strftime("%Y-%m-%d %H:%M"); late = not test and w < -LATE_S
    if test and fix == london_fix_utc(fix.date()): say("値決めの分には --now を使わない(本物の行と同じ時刻になる)", fx); return 1
    if not test and (fix.weekday() > 4 or w > EARLY_S or w < -(GATE_S - 15 if month_end(fix.date()) else LATE_S)):
        say("対象外の時刻(記録しない)。起動は平日の T の 40 分前 〜 30 秒後(月末の日だけ 9 分後まで)。今日の T =", fx, "UTC"); say(clock_note(), err=True); return 1
    try: have = {r["symbol"] for r in load() if key(r)[0] == fx and key(r)[2] == test}
    except Exception as e: have = set(); say("csv を読めない(%s)。記録は続ける" % str(e)[:80], err=True)
    syms = [s for s in SYMS + SYMS60 if s not in (() if test else have) and (not late or s in GATE)]; rows = []
    if not syms: say("この値決めは記録済み(上書きしない)。前の起動が途中で止まっていたなら、T + 61 分より後に --fill", fx); return 0
    if w > LEAD_S: say("値決め %s UTC の %d 秒前まで待つ(あと %d 秒)" % (fx, LEAD_S, w - LEAD_S), err=True); wait_until(T - LEAD_S)
    asyncio.run(snap(fix, syms, rows, test, late)); say(clock_note(), err=True); show(rows); lost = [s for s in syms if s not in [r["symbol"] for r in rows]]; bad = SYMS[0] in lost or late and SYMS[0] not in have
    if late: say("遅い起動なので、月末の門の 5 通貨の 60 分だけを読んだ")
    if lost: say("提示に 1 つも返事が無く、行を書かなかった通貨:", *lost)
    if bad and not test: say("この値決めの AUDNZD の行は無い(登録では「記録なし」の日になる)")
    if test or not rows: return 0 if rows and not bad else 2
    every = {key(r): r for r in rows}
    try: every.update({key(r): r for r in load() if key(r)[0] == fx and not key(r)[2]})   # 途中で止まった前の起動の行も、判定の値は一緒に読む
    except Exception: pass
    rows = list(every.values())
    if month_end(fix.date()): say("月末の門(5 通貨 × 上下)の 60 分: 読めた倍率 %d / 10" % sum(not no(r.get(k)) for r in rows if r["symbol"] in GATE for k in ("call60", "put60")))
    for m in ROUNDS:
        if m > 60 and not any(gaps(r) for r in rows): break
        wait_until(T + 60 * m + 6); say("T + %d 分の読み取り: 新しく入った欄 %d" % (m, refill(rows)))
    say("終わり。値決め %s UTC: 行 %d、まだ空の値 %d(残っていれば、今日のうちに --fill)" % (fx, len(rows), sum(len(gaps(r)) for r in rows)))
    try: ok = (fx, SYMS[0], False) in {key(r) for r in load()}
    except Exception: ok = False
    if not ok and not bad: say("AUDNZD の行は csv に入っていない(.rescue_ のファイルにある)。csv を直して戻し、今日のうちに --fill")   # 登録は csv だけを読むので、書けた日と同じ番号で終わらない
    return 0 if ok and not bad else 2
if __name__ == "__main__": sys.exit(main())
