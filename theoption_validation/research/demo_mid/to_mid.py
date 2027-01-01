#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""theoption 候補 4〜6 を、お試し口座で 1 日 1 本 1,000 円だけ買って確かめる v0.1(お試し口座専用。本番の口座・本番の設定・to_live.py・to_short.py には触れない)。
目的(検証 README 追補445・446、台帳 Q303)。勝率ではなく、次の 5 つを残す:
  1. 買いたい時刻に、その商品が並んでいるか。倍率はいくつか。  2. 1 時間の商品を途中(判定の 5〜10 分前)で買っても 1.90 倍で確定するか。
  3. 断られ方と、返事までの時間。  4. 業者の値が、公開の値と同じ秒に同じだけ動くか(1 秒ごとの値)。  5. 判定の値。
使い方(タスクから to_mid.ps1 が呼ぶ):
  --window nyn   ニューヨーク 11:44〜12:05(平日)。11:55:00 に USDCAD の「下」を 1 本(1 時間の商品、12:00 判定)。月の最後の平日は買わない
  --window l13   ロンドン 12:44〜13:11(平日)。金曜は 12:50:00 に EURUSD の「下」を 1 本(1 時間の商品、13:00 判定)。月〜木は 12:59:00 の値が 12:55:00 か 12:45:00 の値より 0.1 pip 以上安い日だけ、EURUSD の「上」を 1 本(5 分の商品)
  --window list  日本時間 0:00:20 と 1:00:20 から 110 秒(火〜土)。並んでいる商品と倍率の一覧を読むだけ(月末の晩に何が買えるかを、先に見ておくため)
  --check        20 秒だけつなぎ、USDCAD と EURUSD の倍率を画面に出す(買わない)
安全:
  * 接続先・鍵の確かめ・機械の確かめは to_short.py のものをそのまま使う(お試しのホストに固定、お試しの鍵でなければ終わる、自宅の PC でなければ終わる)。
  * 1 日 1 つの脚に 1 本だけ。注文の前に印のファイルを作る(同じ日に 2 回動いても、2 本目は出ない)。返事が無い注文と、意味の分からない番号で断られた注文は、買えているかもしれないので出し直さない(後で履歴を見る)。
  * 倍率が 1.90 より低い時、判定の時刻が合う商品が無い時、値に付いている時刻が 10 秒より古い時、業者の時計との差が分からないか 3 秒より大きい時は、買わずに理由を残す(1 回目も、出し直す前も、毎回見る)。反対向きの脚がある時も買わない(その日の最初に 1 回見る。脚の表は途中で変わらない)。
  * 名前が short_off か mid_off で始まるファイルがこのフォルダーにあれば、買わない(記録と、買わなかった理由の行は残す)。
終わりの番号: 0・2〜8・10 は to_short.py と同じ。11 = to_short.py が読めない、12 = 出番の時間でない(夏と冬で 1 時間ずれるので、両方の時刻に起こす)、13 = 商品の一覧が途中までしか届かなかった(window list だけ)、14 = つながるが、この PC の時計が業者と 3 秒より大きくずれている(check だけ。このままだと買わない)。9 は to_mid.ps1 が付ける(Python が動かなかった)"""
import argparse, asyncio, bisect, datetime as dt, os, re, sys, threading, time
VERSION = "0.1"
HERE = os.path.dirname(os.path.abspath(__file__)); UTC = dt.timezone.utc; JST = dt.timezone(dt.timedelta(hours=9)); ONE = dt.timedelta(days=1)
sys.path.insert(0, HERE) if HERE not in sys.path else None
try: import to_short as sh
except Exception as e: sh = None; print("to_short.py が読めない:", repr(e)[:160])
FIRST_BUY, LAST_BUY = dt.date(2027, 1, 12), dt.date(2027, 5, 31)   # 買うのはこの間だけ(現地の日付)
LAST = {"nyn": LAST_BUY, "l13": LAST_BUY, "list": dt.date(2027, 2, 27), "check": dt.date(2027, 6, 30)}   # 記録の終わり
AMOUNT = 1000; MIN_PAY = 1.90; GAP = 1.2; MAX_OFF = 3.0; FLUSH = 20; OLD = 10; AFTER = 30; HUSH = 20   # OLD = これより古い値では決めない(秒。届いた時刻でも、値に付いている時刻でも)。HUSH = 新しい値がこれだけ届かなければ、線をつなぎ直す(秒)。AFTER = 判定から履歴を読むまで(秒)
AGAIN = {213, 214, 216, 224}; LATER = {227}; GIVE_UP = {13, 209, 210}; FAST = 10   # 出し直すと通ることがある断り(最初の 10 回は 1.2 秒おき、その後は 5 秒おき)/ 「いまは取引できない」(5 秒おきに 5 回まで)/ 出し直しても無駄な断り。ほかの番号は意味が分からないので、返事が無い時と同じに扱う
SPAN = {"nyn": [((11, 44, 0), (12, 5, 0))], "l13": [((12, 44, 0), (13, 11, 0))], "list": [((0, 0, 20), (0, 2, 10)), ((1, 0, 20), (1, 2, 10))]}
LEG = {"H": dict(pair="USDCAD", side="LOW", dur="1H", at=(11, 55, 0), until=(11, 57, 20), judge=(12, 0, 0)),
       "A": dict(pair="EURUSD", side="LOW", dur="1H", at=(12, 50, 0), until=(12, 52, 0), judge=(13, 0, 0)),
       "G": dict(pair="EURUSD", side="HIGH", dur="5M", at=(12, 59, 0), until=(12, 59, 30), judge=None, ref=((12, 55, 0), (12, 45, 0)))}
two = lambda p, f, d: [f"{p}|{f}|{d}|HIGHLOW|{s}" for s in ("LOW", "HIGH")]
NAMES = {"nyn": two("USDCAD", "FE", "1H") + two("USDCAD", "FE", "15M"), "l13": two("EURUSD", "FD", "5M") + two("EURUSD", "FE", "1H") + two("EURUSD", "FE", "15M"), "list": []}
NAMES["check"] = NAMES["nyn"] + NAMES["l13"]; PAIR = {"nyn": "USDCAD", "l13": "EURUSD"}
now = lambda: dt.datetime.now(JST)
mono = time.monotonic   # mono = PC の時計が直されても飛ばない、もう 1 つの時計
def ny_summer(d):
    """ニューヨークの正午が夏時間か(3 月の第 2 日曜〜11 月の第 1 日曜の前日)。"""
    sun = lambda m, n: dt.date(d.year, m, 1 + (6 - dt.date(d.year, m, 1).weekday()) % 7 + 7 * (n - 1)); return sun(3, 2) <= d < sun(11, 1)
def local(win, d, h, m, s=0):
    """現地の日付 d の時刻を JST に直す。nyn = ニューヨーク、l13 = ロンドン、list = 日本。"""
    off = 9 if win == "list" else (-4 if ny_summer(d) else -5) if win == "nyn" else int(sh.uk_summer(d)); return dt.datetime(d.year, d.month, d.day, h, m, s, tzinfo=dt.timezone(dt.timedelta(hours=off))).astimezone(JST)
def window(win, t):
    """まだ終わっていない、いちばん近い窓 = (始まり, 終わり, 現地の日付)。"""
    return min(x for d in (t.date() - ONE, t.date(), t.date() + ONE) for a, b in SPAN[win] for x in [(local(win, d, *a), local(win, d, *b), d)] if t < x[1])
def last_weekday(d):
    """その月の最後の月〜金。"""
    x = dt.date(d.year + d.month // 12, d.month % 12 + 1, 1) - ONE
    while x.weekday() > 4: x -= ONE
    return x
def leg_of(win, d):
    """その日(現地の日付)に買う脚。無ければ None。"""
    return ("H" if d != last_weekday(d) else None) if win == "nyn" and d.weekday() < 5 else ("A" if d.weekday() == 4 else "G") if win == "l13" and d.weekday() < 5 else None
def when(x):
    try: z = dt.datetime.fromisoformat(str(x).replace("Z", "+00:00")); return z if z.tzinfo else z.replace(tzinfo=UTC)
    except ValueError: return None
def stopped(*dirs):   # 見るのはプログラムのフォルダーだけ。記録の置き場に置くと、消しても同期で戻ってくる
    return any(f.lower().startswith(("short_off", "mid_off")) for x in dirs if x and os.path.isdir(x) for f in os.listdir(x))
iso = lambda t: t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]
class Book:
    """届いたものをまとめる。to_short.watch() が、1 件ごとに on_offer()・on() を、あいまに flush() を呼ぶ。
    ticks = 銘柄ごとに 1 秒 1 つ(その秒に最後に届いた値。n = その秒に届いた、新しい時刻の付いた知らせの数。値が同じでも数える)。fast = 買う前後と判定の前後に届いた値の全部。change = 商品ごとの倍率・受付・締め切り(短い商品は倍率と受付だけ)が変わった時だけ。
    state = 商品(名前, 判定の時刻)ごとの、いまの倍率など。offer = 商品の一覧。"""
    THD = ["recv_utc", "asset", "rate", "rate_at", "n"]; FHD = ["recv_utc", "contract", "rate", "rate_at", "strike"]; CHD = ["recv_utc", "contract", "expiration", "payout", "status", "open", "cutoff"]
    kind = "fix"   # watch() が、切れた時のつなぎ直しを 10 秒までにする印(買う窓と同じ扱い)
    def __init__(s, win, log, out=None, day=None, quick=(), main=None):
        s.cuts, s.full, s.first, s.heard, s.hush, s.came, s.seq = -1, False, None, None, 0, {}, 0; s.win, s.log, s.out, s.day, s.quick, s.main = win, log, out, day, list(quick), main; s.offer, s.state, s.ticks, s.last, s.hist, s.raw, s.other = {}, {}, {}, {}, {}, set(), {}; s.fast, s.change, s.offs = [], [], []; s.odd, s.n, s.done = 0, 0, now()
        s.sink = {k: sh.Sink(os.path.join(out, f"mid_{k}_demo_{day:%Y%m%d}_{win}.csv"), h) for k, h in (("ticks", s.THD), ("fast", s.FHD), ("change", s.CHD))} if out else {}
    @property
    def ready(s): return s.cuts >= 0
    @ready.setter
    def ready(s, v):
        """watch() が、つながるたびに真を入れる。切れる前の倍率や受付で決めないように、そこで忘れる。一覧だけを読む窓では、途中までの一覧も捨てる(watch が頼み直す)。"""
        s.cuts += 1; s.first = None; s.state = {}; s.heard = s.heard and mono()
        if s.win == "list" and not s.full: s.offer = {}
    def on_offer(s, fr, t=None):
        if not isinstance(fr, dict) or fr.get("stream") != "contracts" or fr.get("type") not in ("update", "snapshot_complete", "subscribed"): return False
        s.full = s.full or fr.get("type") == "snapshot_complete"; c = sh.obj(sh.obj(fr.get("values")).get("contract")); name = str(c.get("name") or "")
        if fr.get("command") == "DELETE":   # 一覧から消えた知らせ。中身は空で、名前と判定の時刻は key にだけある(短い商品は名前だけ)。また並べば、新しい知らせで戻る
            x = str(fr.get("key") or "").split("|"); e = lambda k: when(k[1]).astimezone(UTC).strftime("%Y_%m_%d_%H_%M_%S") if when(k[1]) else k[1]
            for i, src in enumerate((s.offer, s.state)):
                for k in [k for k in list(src) if k[0] == "|".join(x[:5]) and (len(x) < 6 or e(k) == x[5])]: s.note(i, k); src[k] = (src[k][0], "なし(一覧から消えた)", *src[k][2:]); i and s.change.append([iso(t or now()), *k, *src[k]])
        if name.count("|") == 4: s.note(0, (name, str(c.get("expiration_time") or ""))); s.offer[(name, str(c.get("expiration_time") or ""))] = (c.get("payout_multiplier"), c.get("status"), c.get("open_time"), c.get("cutoff_time"))
        return True
    def note(s, i, k):
        """知らせの届いた順を残す(通し番号。時計だと、続けて届いた 2 つが同じ時刻になることがある)。i = 0 は商品の一覧、1 は値の知らせ。"""
        s.seq += 1; s.came[(i, *k)] = s.seq
    def on(s, fr, t=None):
        if not isinstance(fr, dict) or fr.get("stream") != "contract_data" or fr.get("type") != "update": return False
        v = sh.obj(fr.get("values")); c, a = sh.obj(v.get("contract")), sh.obj(v.get("asset")); name = str(c.get("name") or ""); t = t or now()
        if name not in s.raw and len(s.raw) < 20: s.raw.add(name); s.log.write("cd_raw", fr)   # 形を見るために、商品ごとの最初の 1 件はそのまま残す
        if name.count("|") != 4: return False
        fd = "|FD|" in name; e = str(c.get("expiration_time") or ""); k = (name, "" if fd else e); x = (c.get("payout_multiplier"), c.get("status"), c.get("open_time"), c.get("cutoff_time")); o = s.state.get(k)   # 短い商品(FD)は、判定の時刻が知らせのたびに動いても 1 つの商品として持つ(いつも一番新しい知らせで決める)
        s.note(1, k)
        if o != x:
            s.state[k] = x
            if not (fd and o and o[:2] == x[:2]): s.change.append([iso(t), name, e, *x])
        at = when(a.get("timestamp"))
        try: rate = float(a["rate"])
        except (KeyError, TypeError, ValueError): return False
        if rate != rate: return False   # 数でない値(NaN)
        p = name.split("|")[0]; s.n += 1; new = s.last.get(p, (None, None))[1] != a.get("timestamp"); s.last[p] = (rate, a.get("timestamp")); u = t.astimezone(UTC).replace(microsecond=0); s.ticks[(u, p)] = [iso(t), p, a["rate"], a.get("timestamp"), (s.ticks[(u, p)][4] if (u, p) in s.ticks else 0) + new]
        h = s.hist.setdefault(p, []); i = bisect.bisect_left(h, (at,)) if at else 0
        if at and (i == len(h) or h[i][0] != at):   # 新しい時刻の付いた値だけを数える(同じ値が届き続けても、止まっているのと同じ)
            n = mono(); h.insert(i, (at, rate)); s.first = s.first or n; s.offs.append((n, n - at.timestamp()))
            if abs((t - at).total_seconds()) < 60: s.heard, s.hush = n, 0   # いまの値が届いた(休みの日に 1 件だけ来る、古い値は数えない)
            if len(s.offs) > 4000: s.offs = s.offs[-2000:]
        if name == s.main and any(x <= t < y for x, y in s.quick):
            b = sh.jload(v.get("barrier_strikes")) or []; s.fast.append([iso(t), name, a["rate"], a.get("timestamp"), b[0].get("strike") if isinstance(b, list) and b and isinstance(b[0], dict) else None])
        return True
    def clock(s):
        """この PC の時計が業者より何秒進んでいるか。直近 90 秒の「届いた時刻 − 値に付いている時刻」を小さい順に並べ、5% の所(少なくとも 2 番目)から、通信の 0.1 秒を引く(先の時刻が付いた値が 1 つ混じっても動かない)。
        飛ばないほうの時計(mono)で測って残すので、PC の時計が途中で直されても、すぐ正しい差になる。3 つそろうまでは None。"""
        n = mono(); y = sorted(e for a, e in s.offs[-2000:] if n - a <= 90); return round(now().timestamp() - n + y[max(1, len(y) // 20)] - 0.1, 2) if len(y) >= 3 else None
    def live(s, p, t):
        """いま決めてよいか。つないでから 2 秒ぶんの値があり(つないだ直後の 1 件は古いことがある)、新しい値が最後に届いてから OLD 秒以内で、その値に付いている時刻も OLD 秒以内(t = 業者の時刻)。"""
        n, o, f = mono(), s.offs, s.first; return bool(o and f) and n - f >= 2 and n - o[-1][0] <= OLD and s.value(p, t) is not None   # o・f に写してから見る(受ける側が別の糸で書きかえるので)
    def reached(s, p, moment, t):
        """業者の時計で moment になったか。t = こちらで見積もった業者の時刻。moment から後の時刻の付いた値が届くまで待つ(届かなければ 3 秒まで)。"""
        return t >= moment + dt.timedelta(seconds=0.15) and (any(moment <= x[0] <= t for x in s.hist.get(p, [])[-50:]) or t >= moment + dt.timedelta(seconds=3))
    def value(s, p, moment, back=OLD):
        """業者の時計で moment の時点の値(それまでの最後の値)。back 秒より古ければ None。"""
        h = s.hist.get(p, []); i = bisect.bisect_right(h, (moment, float("inf"))); return h[i - 1] if i and (moment - h[i - 1][0]).total_seconds() <= back else None
    def flush(s, last=False):
        t = now()
        if s.heard and not last and s.hush < 3 and mono() - s.heard > HUSH: s.heard = mono(); s.hush += 1; raise ConnectionError(f"{HUSH} 秒、新しい値が届かない")   # 線はつながったまま黙った時。watch() が受けて、つなぎ直す(続けて 3 回まで)
        if not s.sink or not last and (t - s.done).total_seconds() < FLUSH: return
        s.done = t; z = [s.ticks.pop(k) for k in sorted(k for k in list(s.ticks) if last or k[0] <= t - dt.timedelta(seconds=3))]; f, s.fast = s.fast, []; c, s.change = s.change, []; s.sink["ticks"].add(z, last); s.sink["fast"].add(f, last); s.sink["change"].add(c, last)
    def listing(s, pair=None):
        """商品の一覧を 1 枚の表に(上と下を 1 行に)。pair があれば、その銘柄だけ。"""
        o, t = {}, now().strftime("%H:%M:%S")
        for (name, exp), v in list(s.offer.items()): p, f, d, ty, side = name.split("|"); o.setdefault((p, f, d, ty, exp), {})[side] = v
        g = lambda x, i: (x or (None,) * 4)[i]; return [[s.day, s.win, t, *k, g(v.get("HIGH"), 0), g(v.get("LOW"), 0)] + [g(v.get("LOW") or v.get("HIGH"), i) for i in (1, 2, 3)] for k, v in sorted(o.items()) if pair in (None, k[0])]
LHDR = ["day", "window", "t_jst", "asset", "family", "dur", "type", "expiration", "payout_high", "payout_low", "status", "open", "cutoff"]
THDR = ["day", "local_day", "leg", "contract", "judge_utc", "try", "send_jst", "clock_off_s", "resp_ms", "http", "codes", "ok", "trade_id", "seen_rate", "seen_at", "payout_seen", "status_seen", "cutoff_seen", "strike", "payout_answer", "trading_time", "close_time", "cond", "note"]
def held(leg, t0, t1):
    """買ってから判定までの間に、反対向きを持つ(かもしれない)脚を、to_live.py の表(本番とお試し)から拾う。読めなければ None(= 買わない)。"""
    try:
        m, L = sh.live(), LEG[leg]; o = []
        for d in (t0.date() - ONE, t0.date()):
            for x in list(m.due_legs(d)) + [y for y in m.DEMO_LEGS if m.is_due_today(y, d)]:
                if x["pair"] == L["pair"] and x.get("sel") != L["side"] and m.jst(d, x["entry"]) < t1 and m.judge_utc(x, d) > t0: o.append(x["id"])
        return o
    except Exception as e: print("脚の表が読めない:", repr(e)[:120]); return None
mark = lambda out, d, leg: os.path.join(out, "_diag", "locks", f"mid_{d}_{leg}.lock")   # その日の 1 本を出した印
def take(out, d, leg):
    try: os.close(os.open(mark(out, d, leg), os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return True
    except FileExistsError: return False
def condition(q, leg, win, d):
    """G の条件。(買ってよいか, 残す文字, 買わない理由)。0.1 pip = 0.00001。"""
    L = LEG[leg]
    if "ref" not in L: return True, "", ""
    v0 = q.value(L["pair"], local(win, d, *L["at"])); r = [q.value(L["pair"], local(win, d, *x)) for x in L["ref"]]; note = " ".join(f"{h:02d}:{m:02d}={v[1] if v else '-'}" for (h, m, _), v in zip((L["at"],) + L["ref"], [v0] + r))
    if v0 is None or not any(r): return False, note, "比べる値が無い"
    ok = any(x and round((v0[1] - x[1]) * 1e5) <= -1 for x in r); return ok, note, "" if ok else "条件に合わない日(直前に下げていない)" if all(r) else "比べる値が無い"
def product(q, leg, win, d, broker):
    """いま買える商品 = (名前, 判定の時刻の文字か None, 倍率, 受付, 締め切り, 買えない理由, 倍率が低い日か)。切れる前の一覧は、つなぎ直した後は使わない。ただし「一覧から消えた」という印だけは覚えておく(また並べば、新しい知らせで戻る)。"""
    L = LEG[leg]; fam = "FD" if L["judge"] is None else "FE"; name = f"{L['pair']}|{fam}|{L['dur']}|HIGHLOW|{L['side']}"; want = None if fam == "FD" else local(win, d, *L["judge"])
    c = [(q.came.get((i, *k), 0), i, k[1], v) for i, src in ((1, q.state), (0, {k: v for k, v in list(q.offer.items()) if not q.cuts or str(v[1]).startswith("なし(")})) for k, v in list(src.items()) if k[0] == name and (want is None or when(k[1]) == want)]
    if not c: return name, None, None, None, None, "つなぎ直した後、この商品の知らせがまだ届かない" if q.cuts > 0 and any(k[0] == name and (want is None or when(k[1]) == want) for k in list(q.offer)) else "判定の時刻が合う商品が無い" if want else "商品が無い", False   # 切れる前の一覧にはあった = こちらの線のせいで分からないだけ。業者の側の理由には数えない
    _, _, exp, (pay, status, _, cut) = max(c, key=lambda x: x[:2]); ng = ""; low = False   # 一番新しく届いた知らせで決める
    try: x = float(pay); low = x < MIN_PAY - 1e-9; ng = f"倍率が {pay}" if low else "" if x >= MIN_PAY - 1e-9 else f"倍率が読めない({pay})"
    except (TypeError, ValueError): ng = f"倍率が読めない({pay})"
    if not ng and str(status).lower() != "open": ng = f"受付が {status}"
    if not ng and when(cut) and when(cut) <= broker: ng = "締め切りの後"
    return name, exp if want else None, pay, status, cut, ng, low
def buy(key, q, log, out, win, d, leg, day, sleep=time.sleep, res=None):
    """その日の 1 本。断られた時だけ、決めた時刻まで出し直す。1 回の注文ごとに 1 行、買わない日も理由を 1 行残す。"""
    res = [] if res is None else res; L = LEG[leg]; t0, t1 = local(win, d, *L["at"]), local(win, d, *L["until"]); end = local(win, d, *L["judge"]) if L["judge"] else t1 + dt.timedelta(minutes=5); table = sh.Sink(os.path.join(out, "mid_trades_demo.csv"), THDR); off = ng = None; cond = ""; broker = lambda: now() - dt.timedelta(seconds=off or 0); live = lambda: q.live(L["pair"], broker())
    def put(note, p=(None,) * 7, n=0, send=None, ms=None, http=None, codes=(), ok=False, trade="", seen=(None, None), ans=None):
        a = ans or {}; op = sh.obj(a.get("order_properties")); res.append(dict(ok=ok, trade=trade, send=send, end=end, note=note)); je = when(p[1]) if p[1] else None
        table.add([[day, d, leg, p[0] or f"{L['pair']}|{L['dur']}|{L['side']}", je.strftime("%Y-%m-%dT%H:%M:%SZ") if je else None, n, send.strftime("%H:%M:%S.%f")[:-3] if send else None, off, ms, http, "/".join(map(str, codes)), int(ok), trade, *seen, p[2], p[3], p[4], op.get("strike"), a.get("payout_multiplier"), a.get("trading_time"), a.get("close_time"), cond, note]], True); log.say(leg, note or ("買えた" if ok else "断られた"), list(codes) or "", op.get("strike") or "")
    def tick():
        """業者の時計との差を測り直す。値が止まっている間と、測れない時(長く途切れた直後で、値がまだ 3 つそろわない)は、前に測った差のまま。"""
        nonlocal off
        x = q.clock() if live() else None; off = off if x is None else x
    def look():
        """いまの商品。業者の側の理由で買えないと分かれば、ng に残す(その後に線が切れても、その理由のまま)。買える状態に戻れば消す。
        分かる = 値が生きている時、つないだ後にその商品の知らせが届いている時、一覧が最後まで届いていて 1 度も切れていない時。"""
        nonlocal ng
        p = product(q, leg, win, d, broker()); ng = p if p[5] and not p[5].startswith("つなぎ直した") and (live() or p[2:4] != (None, None) or q.full and not q.cuts) else ng if p[5] else None; return p
    def pick():
        """いま買える商品と、買えない時の理由。値が止まっている・商品がまだ届いていない・閉じている間は、決めた時刻まで待つ(倍率が低い日は、そこで終わる)。買えるようになったらすぐ送る(待つ間に変わった倍率や受付で送らないため)。"""
        while True:
            tick(); p = look()
            if broker() >= t1: return ng or p, ng[5] if ng else p[5] if p[5] and live() else "時間切れ" if n or live() else "値が途切れている"
            if live() and (p[6] or not p[5]): return p, p[5]
            sleep(0.2)
    while now() < t0 - dt.timedelta(seconds=3): sleep(min(1, max(0.005, (t0 - dt.timedelta(seconds=3) - now()).total_seconds())))
    if os.path.exists(mark(out, d, leg)): log.say(leg, "今日はもう出している → 買わない"); return res   # 同じ日の 2 回目の起動。理由の行も足さない
    h = held(leg, t0, end); past = now() >= t1; off = q.clock(); fit = lambda: off is not None and abs(off) <= MAX_OFF and live()
    while broker() < t1 and now() < t1 + dt.timedelta(minutes=5) and not (fit() and q.reached(L["pair"], t0, broker())):   # つなぎ直しの途中や、値が止まっている間は、新しい値が届くまで待つ(値に付いた時刻が何十分も古いまま進む日は、こちらの時計で終わる)
        sleep(0.05 if abs((t0 - broker()).total_seconds()) < 4 else 0.2); off = q.clock()
        if broker() >= t0: look()
    far = off is not None and abs(off) > MAX_OFF; ours = "反対向きの確かめができない" if h is None else "反対向きの脚がある " + "/".join(h) if h else "off のファイルがある" if stopped(HERE, sh.HERE) else ""   # ours = こちらの側の理由(商品や倍率より先に見る。止めている間の、倍率の低い日だけが数えられないように)
    if not fit() or broker() >= t1:   # 買ってよい時刻のうちに、値がそろわなかった
        if ng and not (past or far or ours): _, cond, why = condition(q, leg, win, d); put(why or ng[5], ng); return res   # 値は来ないが、商品が並んでいない・受付が開いていないことは分かっている = 業者の側の理由。G は、条件が分からなければそちら(数えない日)
        put("時間を過ぎている" if past else f"業者の時計との差が {off} 秒" if far else ours or ("値が届かず、業者の時計との差が分からない" if off is None else "時間を過ぎている" if live() else "値が途切れている")); return res
    if ours: put(ours); return res
    go, cond, why = condition(q, leg, win, d)
    if not go: put(why); return res
    n = late = 0; mine = False; prop = L["judge"] is not None
    while True:
        p, why = pick(); x = q.clock(); off = x if x is not None and abs(x) > MAX_OFF else off   # PC の時計が大きく飛ぶと、待つ間は値が古く見えて差を測り直せない。ここでもう 1 度だけ測る
        why = "off のファイルがある" if stopped(HERE, sh.HERE) else f"業者の時計との差が {off} 秒" if abs(off) > MAX_OFF else why or ("時間切れ" if broker() >= t1 else "")
        if why: put(why, p, n); break   # 止める印・時計のずれ(こちらの側)・倍率が低い・受付が閉じたまま・時間切れ
        if not mine:   # 印は、1 回目を送る直前に付ける。ファイルを作るのに手間取ることがあるので、付けた後に、もう 1 度だけ上の確かめをしてから送る
            if not take(out, d, leg): log.say(leg, "今日はもう出している → 買わない"); break
            mine = True; continue
        n += 1; t, m0 = now(), mono(); body = {"contract": p[0], "amount": AMOUNT, "order_type": "market"}
        if prop: body["order_properties"] = {"expiration_time": p[1] or (broker().astimezone(UTC) + dt.timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}
        seen = q.last.get(L["pair"], (None, None)); st, r = sh.rest("/trading/buy", key, body); r = r if isinstance(r, dict) else {}; ms = round((mono() - m0) * 1000); a = sh.obj(r.get("data")); won = r.get("status") == "success"; ok = won and a.get("trade") not in (None, ""); c = [] if won or isinstance(st, int) and st >= 500 else sh.codes(r); unsent = not won and not c and str(r.get("error") or "").startswith("URLError("); odd = [] if st == 429 else [x for x in c if x not in AGAIN | LATER | GIVE_UP | {103}]   # odd = 意味の分からない番号(429 = 混みすぎ。受け付けていないので、番号が付いていても出し直してよい)
        log.write("buy", {"leg": leg, "req": body, "http": st, "ms": ms, "clock": off, "body": r}); put("" if ok or c and not odd else f"返事なし(番号 {'/'.join(map(str, odd))} の意味が分からない。買えたか不明)" if odd else "返事なし(成功の返事に、取引の番号が無い)" if won else "送れなかった" if unsent else f"受け付けられなかった(http {st})" if isinstance(st, int) and 400 <= st < 500 else "返事なし(買えたか不明)", p, n, t, ms, st, c, ok, str(a.get("trade")) if ok else "", seen, a)
        if ok: break
        wait = GAP if n < FAST else 5.
        if odd: break   # 買えているかもしれないので、出し直さない
        elif unsent: sh.forget(sh.BASE)
        elif 103 in c and not prop: prop = True
        elif set(c) & GIVE_UP or 103 in c: break
        elif set(c) & AGAIN or st == 429: pass
        elif c: late += 1; wait = 5.   # 227(いまは取引できない)
        else: break   # 返事が無い。買えているかもしれないので、出し直さない
        if late >= 5: break
        sleep(max(0.6, wait - (mono() - m0)))   # 返事までの時間と間隔は、飛ばないほうの時計で測る
    table.add([], True); return res
def results(key, log, out, res, win, d, sleep=time.sleep):
    """判定が終わったら履歴を読み、この実測で買った分だけを mid_results_demo.csv に足す。直近 98 時間に書けなかった分(週末をまたぐ木曜・金曜の分も)と、返事が無かった注文のうち実は買えていたものも拾う。戻り値 = (足した数, 買えたのに履歴にまだ無い数)。"""
    path = os.path.join(out, "mid_results_demo.csv"); quiet = any("返事なし" in r["note"] for r in res); added = 0; want, mute, seen = {}, {}, set(); old = now() - dt.timedelta(hours=98)   # 98 時間 = 木曜の夜(G)の分が、月曜の夜の回に入る長さ
    start = lambda g, e: local("nyn" if g == "H" else "l13", dt.date.fromisoformat(e), *LEG[g]["at"]); f = lambda z: z.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for p in ("mid_trades_demo.csv", "mid_trades_demo_b.csv"):
        try:
            with open(os.path.join(out, p), encoding="utf-8-sig", errors="replace") as z: rows = [x.split(",") for x in z.read().replace("\x00", "").splitlines()]
        except OSError: continue
        for x in rows:
            try:
                if len(x) != len(THDR) or x[2] not in LEG or start(x[2], x[1]) < old: continue
            except ValueError: continue   # 壊れた行
            if x[11] == "1" or x[23].startswith("返事なし"): seen.add((x[2], x[1]))   # 断られた行しか無い日は、最後の 1 回の行を書く前に止まったかもしれないので、履歴でも探す
            if x[11] == "1" and x[12]: want[x[12]] = start(x[2], x[1])
            if x[23].startswith("返事なし"): mute[(x[2], x[1])] = start(x[2], x[1])
    for r in res:
        if r["ok"] and r["trade"]: want.setdefault(r["trade"], now())
        if "返事なし" in r["note"] and leg_of(win, d): mute.setdefault((leg_of(win, d), str(d)), start(leg_of(win, d), str(d)))
    died = {}   # 印のファイルはあるのに、買えた行も返事なしの行も無い日 = 全部断られたか、印を付けた後の確かめで送らなかったか、送った後・書く前にプログラムが止まったか、表に書けなかった日。履歴に取引があれば、注文の表に行を足す
    for x in os.listdir(os.path.join(out, "_diag", "locks")):
        m = re.fullmatch(r"mid_(\d{4}-\d\d-\d\d)_([HAG])\.lock", x); z = (m[2], m[1]) if m else None
        if z and z not in seen and start(*z) >= old: died[z] = mute[z] = start(*z)
    have = sh.seen_ids(path) | sh.seen_ids(path[:-4] + "_b.csv"); sent = [r for r in res if r["send"]]
    if sent:
        end = max(r["end"] for r in sent) + dt.timedelta(seconds=AFTER)
        while now() < end: sleep(min(5, max(0.1, (end - now()).total_seconds())))
    if set(want) <= have and not mute: return 0, 0
    def lost(x):
        """返事が無かった注文か: 同じ銘柄・同じ向きで、狙った時刻の 10 秒前から 4 分後までに始まった取引(登録の文と同じ当て方)。当たった (脚, 日付) か None"""
        t, c = when(x.get("start_time")), str(x.get("contract")); return next((z for z, t0 in mute.items() if t and c.startswith(LEG[z[0]]["pair"] + "|") and c.endswith("|" + LEG[z[0]]["side"]) and -10 <= (t - t0).total_seconds() <= 240), None)
    for k in range(4):
        far = any(t < now() - dt.timedelta(hours=25) for t in [v for i, v in want.items() if i not in have] + list(mute.values())); hours = (98, 72)[k % 2] if far else 26   # 古い分が残っている時だけ、さかのぼる長さをのばす(72 時間は to_live.py が毎日使っている長さ)
        st, h = sh.rest("/history/trades", key, {"reportFromTime": f(now() - dt.timedelta(hours=hours)), "reportToTime": f(now())}); rows = sh.obj(h.get("data")).get("results") if isinstance(h, dict) else None
        good = [x for x in (rows if isinstance(rows, list) else []) if isinstance(x, dict) and str(x.get("status")).lower() == "closed"]; new = [x for x in good if str(x.get("trade_action_id")) not in have and (str(x.get("trade_action_id")) in want or lost(x))]
        if new: log.write("history", new); sh.Sink(path, sh.RHDR).add([[x.get(c) for c in sh.RHDR] for x in new], True); have |= {str(x.get("trade_action_id")) for x in new}; added += len(new)
        for z, x in [(lost(x), x) for x in good]:   # 結果の表にもう書いた取引でも、注文の表に行が無ければ足す
            if z in died: del died[z]; t = when(x["start_time"]).astimezone(JST); sh.Sink(os.path.join(out, "mid_trades_demo.csv"), THDR).add([[start(*z).date(), z[1], z[0], x.get("contract"), None, 1, t.strftime("%H:%M:%S.%f")[:-3]] + [None] * 4 + [0] + [None] * 11 + ["返事なし(注文の表に無い取引が、履歴で見つかった)"]], True)
        if st != 200 or not isinstance(rows, list): log.write("history_http", {"hours": hours, "http": st, "body": h})
        if set(want) <= have and st == 200 and isinstance(rows, list) and (added or not quiet or k >= 1): break
        if k == 3: log.write("history_raw", {"want": sorted(set(want) - have), "http": st, "body": h})   # 買えた取引が最後まで見つからない時は、何が返ってきたかを残す
        sleep(20)
    return added, len(set(want) - have)
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--window", choices=["nyn", "l13", "list"]); ap.add_argument("--check", action="store_true"); a = ap.parse_args(argv); win = a.window or "check"; t = now()
    if sh is None: return 11
    key = os.environ.get("THEOPTION_API_KEY", "").strip()
    if not key: print("お試しの鍵(THEOPTION_API_KEY)が無い"); return 2
    if sh.jwt_iss(key) != "TheOptionDemo": print("鍵がお試し用ではない → 何もしない"); return 3
    cfg = sh.config(); base = os.environ.get("THEOPTION_OUT") or cfg.get("out") or os.path.join(HERE, "out"); me = sh.machine_ok(cfg, base)
    if not me: print("機械の役割が読めない → 何もしない" if me is None else "お試し口座を動かしている自宅の PC ではない → 何もしない"); return 10 if me is None else 6
    w = (t, t + dt.timedelta(seconds=20), t.date()) if win == "check" else window(win, t); d = w[2]
    if d > LAST[win]: print("実測の期間が終わった → 何もしない"); return 7
    if win != "check":
        if d.weekday() not in ((1, 2, 3, 4, 5) if win == "list" else (0, 1, 2, 3, 4)): print("曜日が違う"); return 12
        if (w[0] - t).total_seconds() > 1800: print("始まりまで 30 分より長い → 終わる"); return 12
    out = os.path.join(base, "standby"); os.makedirs(os.path.join(out, "_diag", "locks"), exist_ok=True); sh.live().install_dns_fallback(out); sh.keep_address(); w = (now(), now() + dt.timedelta(seconds=20), d) if win == "check" else w; day = w[0].date(); log = sh.Log(os.path.join(out, f"mid_demo_{day:%Y%m%d}.jsonl")); sh.keep_awake()
    leg = leg_of(win, d); go = bool(leg) and FIRST_BUY <= d <= LAST_BUY; quick = []; main_name = None
    if leg:
        L = LEG[leg]; s = lambda x: dt.timedelta(seconds=x); j = local(win, d, *L["judge"]) if L["judge"] else local(win, d, *L["at"]) + dt.timedelta(minutes=5); quick = [(local(win, d, *L["at"]) - s(30), local(win, d, *L["until"]) + s(20)), (j - s(15), j + s(15 if L["judge"] else 45))]; main_name = f"{L['pair']}|{'FE' if L['judge'] else 'FD'}|{L['dur']}|HIGHLOW|{L['side']}"
    log.say(f"to_mid v{VERSION} {win} {w[0]:%H:%M:%S}〜{w[1]:%H:%M:%S} 現地の日付 {d}", (f"買う日({leg})" + ("・off のファイルがあるので注文は出さない" if stopped(HERE, sh.HERE) else "")) if go else "読むだけ")
    while now() < w[0]: time.sleep(min(5, max(0.05, (w[0] - now()).total_seconds())))
    q = Book(win, log, out if win in ("nyn", "l13") else None, day, quick, main_name); R = []
    def side():
        try: buy(key, q, log, out, win, d, leg, day, res=R)
        except Exception as e:   # 値の記録は続ける。買わなかった日も理由の行を残す(印の後なら、送ったかもしれないので、results() が履歴でも探す)
            log.write("error", "buy " + repr(e)[:300]); log.say("買う所でつまずいた:", repr(e)[:200]); why = "つまずいた(" + re.sub(r"[,\r\n\"]", " ", repr(e))[:80] + ")"
            if not R: sh.Sink(os.path.join(out, "mid_trades_demo.csv"), THDR).add([[day, d, leg, f"{L['pair']}|{L['dur']}|{L['side']}", None, 0] + [None] * 5 + [0] + [None] * 11 + [why]], True)
    th = threading.Thread(target=side, daemon=True) if go else None; th and th.start()
    asyncio.run(sh.watch(key, q, log, w[1], NAMES[win])); th and th.join(60); q.flush(True); z = q.listing(PAIR.get(win))
    if z and win != "check": sh.Sink(os.path.join(out, f"mid_list_demo_{day:%Y%m%d}.csv"), LHDR).add(z, True)
    log.say("届いた値", q.n, "件・商品", len(q.offer), "件・読めない形", q.odd, "件・時計の差", q.clock(), "秒")
    askew = False; shut = win == "check" and bool(q.offer) and not any(str(v[1]).lower() == "open" for (n, _), v in list(q.offer.items()) if n in NAMES["check"])   # 一覧は届くが、どれも受け付けていない = 相場が閉まっている
    if win == "check":
        for r in q.listing():
            if r[3] in PAIR.values() and r[6] == "HIGHLOW" and (r[4], r[5]) in (("FE", "1H"), ("FE", "15M"), ("FD", "5M")): e = when(r[7]); print(f"  {r[3]} {r[5]:>3} 判定 {e.astimezone(JST):%m/%d %H:%M}" if e and r[4] == "FE" else f"  {r[3]} {r[5]:>3} 買ってから 5 分", f"倍率 上 {r[8]}・下 {r[9]} 受付 {r[10]}")
        off = q.clock(); askew = off is not None and abs(off) > MAX_OFF and not shut
        if askew: print(f"注意: この PC の時計が、業者と {off} 秒ずれています。このままだと、記録だけで買いません。Windows の設定で時刻を同期してください。")
        if off is None and q.n and not shut: print("業者の値が動いていません(業者が閉まっている時間 = 土曜の朝から月曜の朝 8 時まで・平日の朝 6〜8 時・業者の休みの日なら正常です)。")
    if win in ("nyn", "l13"): n, miss = results(key, log, out, R, win, d); log.say("注文", sum(1 for r in R if r["send"]), "回・買えた", sum(r["ok"] for r in R), "本・結果", n, "行" + (f"・履歴にまだ無い {miss} 本" if miss else ""))
    return 14 if askew else 4 if shut and not q.odd else (0 if q.full else 13) if win == "list" and q.offer else 0 if q.n else 8 if q.odd or q.offer else 4 if q.ready else 5
if __name__ == "__main__": sys.exit(main())
# end
