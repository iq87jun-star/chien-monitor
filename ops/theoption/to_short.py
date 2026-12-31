#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""theoption 短期の商品(買った時から 30 秒〜5 分で判定)の実測 v0.7(お試し口座専用。本番の口座・本番の設定・to_live.py には触れない)。
目的(検証 README 追補425・427・428、台帳 Q239・Q253・Q256・Q257):
  1. いまの倍率と、スプレッド型の線が値から何 pip 離れているかを、仲値の前後と昼に読んで残す。ロンドン 16:00 の前後は、短期のある 7 通貨の値を毎秒残す(値決めの直後の戻り = 台帳 Q245・Q265 を、業者の値で数え直すため)。
  2. ゴトー日の仲値の直後に、1 分と 3 分の「下」を 3 通貨ずつ 1,000 円で買い、建値・判定の時刻・断られ方を残す。
  3. 暗号資産の業者の値を残す(土日は 1 日中・毎分、毎日 20 時は 15 分だけ・毎秒)。公開の取引所の値と比べるため。20:05 に 5 分の「下」を 2 本だけ買う。
使い方(タスクから to_short.ps1 が呼ぶ):
  --window fix     9:45:00〜9:59:30(平日。ゴトー日で月曜・水曜でない日だけ、9:55:08 から 6 本買う)
  --window noon    12:20〜12:24(平日、読むだけ)     --window ldn  ロンドン 15:57〜16:08(平日、読むだけ)
  --window crypto  20:00〜20:15(毎日・1/31 まで。20:05:00 から 2 本買う)
  --window wk      土日の 8:00〜翌 4:50(読むだけ)   --check  20 秒だけつなぎ、いまの倍率を画面に出す(買わない)
安全:
  * 接続先はお試しのホストに固定。鍵の発行者が TheOptionDemo でない時、予備の機械(自宅の PC)でない時は、何もせず終わる。
  * 1 本 1,000 円、為替は 1 日 6 本・暗号資産は 1 日 2 本まで。1 本ごとに印のファイルを先に作り、同じ日の二重の注文を防ぐ。返事が無い注文は出し直さない。
  * 反対向きを同時に持たない: 9:40 の「上」が 9:55:00 に終わるのを業者の時計で 8 秒待つ。同じ鍵で 9:55 に出るお試しの脚(AUDJPY)の注文が済むまでも待ち、9:56:05 までに済まない日は買わない。朝に「上」を買って翌朝まで持つ月曜・水曜は、買わない。ほかの日も、to_live.py の脚の表に 9:55 をまたぐ「上」があれば、その通貨は買わない。
  * 時刻は業者の時計で測る(配信の値に付いてくる時刻との差)。差が分からない時と、3 秒より大きい時は、買わない。
  * 名前が short_off で始まるファイルがフォルダーにあれば、買わない(記録だけ)。
終わりの番号: 0 = 読めた、2 = 鍵が無い、3 = お試しの鍵でない、4 = つながったが値が無い(業者が閉まっている)、5 = つながらない、6 = 自宅の PC でない、7 = 期間が終わった、8 = 値が 1 つも読めない(形が違う、または倍率の一覧だけ届いた)、10 = 機械の役割が読めない(to_live.py か設定が壊れている)。9 は to_short.ps1 が付ける(Python が動かなかった)"""
import argparse, asyncio, base64, datetime as dt, json, os, re, socket, statistics, sys, threading, time
VERSION = "0.7"
HERE = os.path.dirname(os.path.abspath(__file__)); UTC = dt.timezone.utc; JST = dt.timezone(dt.timedelta(hours=9))
BASE = "https://apidemo.theoption.com/v1"; WSS = "wss://gatewaydemo.theoption.com/v1/ws"   # お試し固定
FIRST_BUY = dt.date(2027, 1, 6)   # これより前は買わない(年明け最初の本番の発注を確かめてから)
LAST = {"fix": dt.date(2027, 2, 26), "noon": dt.date(2027, 2, 26), "ldn": dt.date(2027, 2, 27), "crypto": dt.date(2027, 1, 31), "wk": dt.date(2027, 3, 29), "check": dt.date(2027, 3, 29)}   # 記録の終わり(ldn は 2/26 のロンドンまで、wk は 3/28 の晩まで)
ASK = 600; AMOUNT = 1000; GAP = 1.2; BUCKET = 10; MAX_OFF = 3.0; FLUSH = 20
YEN, COIN = ("USDJPY", "EURJPY", "GBPJPY"), ("XBTUSD", "ETHUSD"); SECS = {"30S": 30, "1M": 60, "3M": 180, "5M": 300}
PLAN = {"fix": ([(p, d) for d in ("1M", "3M") for p in YEN], (9, 55, 8), (9, 56, 15)), "crypto": ([(p, "5M") for p in COIN], (20, 5, 0), (20, 5, 30))}
ORDER_DUR = {"1M": ["60S", "1M"]}   # 1 分の商品は、配信では 1M、注文では 60S(同じ API を使う人の記録)。名前が通らなければ 1M でも出してみる
RETRY = {213, 214, 216, 224, 999}; GIVE_UP = {13, 209, 210}   # 出し直すと通ることがある断り / 出し直しても無駄な断り(鍵・最低額・取引量の上限)。ほかの番号(227 も)は、名前違いか一時の断りか分からない
QUICK = {"fix": [((9, 54, 30), (9, 57, 20), None), ((9, 57, 20), (9, 59, 28), "3M")], "crypto": [((20, 4, 50), (20, 5, 40), "5M"), ((20, 9, 50), (20, 10, 45), "5M")]}   # 届いた値を全部残す時間(買う前後と、判定の前後)。長さがある所は、その長さの素の上下だけ
both = lambda p, d, ty: [f"{p}|FD|{d}|{ty}|{s}" for s in ("HIGH", "LOW")]
FIX = [f"{p}|FD|{d}|HIGHLOW|LOW" for d in ("1M", "3M") for p in YEN] + both("USDJPY", "1M", "SPREAD") + both("USDJPY", "3M", "SPREAD") + both("USDJPY", "5M", "SPREAD") + both("EURJPY", "1M", "SPREAD")
NAMES = {"fix": FIX, "ldn": [f"{p}|FD|{d}|HIGHLOW|LOW" for p in YEN + ("AUDJPY", "NZDJPY", "EURUSD", "AUDUSD") for d in ("1M", "5M")], "noon": FIX + both("USDJPY", "30S", "SPREAD") + both("USDJPY", "1M", "TOUCH") + both("GBPJPY", "1M", "SPREAD"),
         "crypto": [n for p in COIN for n in both(p, "5M", "HIGHLOW") + both(p, "5M", "SPREAD") + [f"{p}|FD|1M|HIGHLOW|HIGH"]], "wk": [f"{p}|FD|5M|HIGHLOW|HIGH" for p in COIN]}
NAMES["check"] = FIX[:8] + NAMES["wk"]; assert max(map(len, NAMES.values())) == 20   # 購読は 20 本まで(2026-10-26 の記録で 20 本を 4 時間保てた)。仲値の時は、ほかの脚の接続と重なるので 14 本に抑える
now = lambda: dt.datetime.now(JST)
def jwt_iss(key):
    try: p = key.split(".")[1]; return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)).decode("utf-8")).get("iss")
    except Exception: return None
def rest(path, key, body=None, timeout=10): return live().rest(BASE, path, key, body, timeout)   # to_live.py のものを借りる(注文では転送を追わない。途中で切れた返事でも落ちない)
ADDR = {}   # 引けた接続先(keep_address)。つながらなかった相手の分だけ消して、引き直す
def forget(url):
    """つながらなかった接続先だけ、次は引き直す。"""
    h = url.split("//", 1)[1].split("/", 1)[0].split(":")[0]; [ADDR.pop(k, None) for k in list(ADDR) if k[0] == h]
def keep_address(sec=1200, tick=time.monotonic):
    """業者の名前を引いた答えを 20 分だけ使い回す。自宅の PC では、名前を引くのに 1 秒より長くかかることが 6 回に 1 回、12 秒のこともある(12/12〜12/31 の測定)。注文のたびに引き直すと、短い時間に買いきれず、約定までの秒も正しく測れない。"""
    f = socket.getaddrinfo; hosts = {u.split("//", 1)[1].split("/", 1)[0].split(":")[0] for u in (BASE, WSS)}
    def g(host, port=None, *a, **k):
        if host not in hosts: return f(host, port, *a, **k)
        c = (host, port, a[1] if len(a) > 1 else k.get("type", 0)); x = ADDR.get(c)
        if not x or tick() - x[0] > sec: r = f(host, port, *a, **k); x = ADDR[c] = (tick(), r)
        return x[1]
    socket.getaddrinfo = g
    for u in (BASE, WSS):   # 先に 1 回引いておく
        h, _, n = u.split("//", 1)[1].split("/", 1)[0].partition(":")
        try: socket.getaddrinfo(h, int(n or 443), 0, socket.SOCK_STREAM)
        except OSError as e: print("名前が引けない:", h, repr(e)[:100], flush=True)
def codes(r):
    e = r.get("errors") if isinstance(r, dict) else None; return [x["errorCode"] for x in (e if isinstance(e, list) else []) if isinstance(x, dict) and isinstance(x.get("errorCode"), (int, str))]
def uk_summer(d):
    """その日のロンドン 16:00 が夏時間か(3 月の最後の日曜〜10 月の最後の日曜の前日)。"""
    last = lambda m: max(dt.date(d.year, m, x) for x in range(25, 32) if dt.date(d.year, m, x).weekday() == 6); return last(3) <= d < last(10)
def window(kind, t):
    """(始まり, 終わり)JST。過ぎていれば None。"""
    d = t.date(); at = lambda h, m, s=0, dd=d: dt.datetime(dd.year, dd.month, dd.day, h, m, s, tzinfo=JST)
    if kind == "fix": w = (at(9, 45), at(9, 59, 30))
    elif kind == "noon": w = (at(12, 20), at(12, 24))
    elif kind == "crypto": w = (at(20, 0), at(20, 15))
    elif kind == "wk": d0 = d if t.hour >= 5 else d - dt.timedelta(days=1); w = (at(8, 0, 0, d0), at(4, 50, 0, d0 + dt.timedelta(days=1)))   # 夜中に起動し直した時は、前の日の続き
    else:   # ロンドンの日付 L の 16:00 = 夏は翌日 0:00 JST、冬は翌日 1:00 JST。0 時台に動く時は前の日のロンドン
        L = d if t.hour >= 12 else d - dt.timedelta(days=1); m = dt.datetime(L.year, L.month, L.day, 15 if uk_summer(L) else 16, tzinfo=UTC).astimezone(JST); w = (m - dt.timedelta(minutes=3), m + dt.timedelta(minutes=8))
    return w if t < w[1] else None
def live():
    sys.path.insert(0, HERE) if HERE not in sys.path else None; import to_live; return to_live   # 読むだけの部品(暦・機械の役割・返事の見分け)を借りる
def is_fix_day(d):
    try: return bool(live().is_gotobi(d))
    except Exception as e: print("暦が読めない → 買わない:", repr(e)[:120]); return False
def config():
    try: c = json.load(open(os.path.join(HERE, "to_config.json"), encoding="utf-8-sig")); return c if isinstance(c, dict) else {}
    except Exception: return {}
def machine_ok(cfg, base):
    """予備の機械(自宅の PC)で、お試し口座の脚をこの機械が動かしている時だけ True。本番の機械では動かさない(二重の注文と、本番の発注への負荷を防ぐ)。読めない時は None。"""
    try: m = live(); return m.machine_role(cfg) == "standby" and bool(m.standby_demo_ok(cfg, base))
    except Exception as e: print("機械の役割が読めない:", repr(e)[:120]); return None
def jload(x):
    if isinstance(x, (dict, list)): return x
    try: return json.loads(x) if x else None
    except (TypeError, ValueError): return None
def obj(x):
    """入れ物を辞書にそろえる(JSON の文字でも、リストに入った 1 つでも読む)。読めなければ空。"""
    x = jload(x); x = next((y for y in x if isinstance(y, dict)), None) if isinstance(x, list) else x; return x if isinstance(x, dict) else {}
class Log:
    def __init__(s, path): s.path = path; s.lock = threading.Lock()
    def write(s, kind, obj):
        try:
            with s.lock, open(s.path, "a", encoding="utf-8") as f: f.write(json.dumps({"recv_utc": dt.datetime.now(UTC).isoformat(), "kind": kind, "frame": obj}, ensure_ascii=False) + "\n")
        except OSError as e: print("記録を書けない:", repr(e)[:120], flush=True)
    def say(s, *a): print(now().strftime("%m/%d %H:%M:%S"), *a, flush=True)
def add_csv(path, hdr, rows):
    try:
        with open(path, "rb") as f: f.seek(-1, 2); end = f.read(1)
    except OSError: end = b""   # まだ無いか、空
    with open(path, "a", encoding="utf-8", newline="") as f:
        if not end: f.write(",".join(hdr) + "\n")
        elif end != b"\n": f.write("\n")   # 前の回が書きかけで終わっていたら、行を分ける
        for r in rows: f.write(",".join("" if x is None else str(x).replace(",", ";").replace("\n", " ") for x in r) + "\n")
class Sink:
    """CSV に少しずつ足す。書けない時(Excel で開いている等)は持っておき、次に書く。最後まで書けなければ別の名前で残す。"""
    def __init__(s, path, hdr): s.path, s.hdr, s.wait = path, hdr, []
    def add(s, rows, last=False):
        s.wait += rows
        for p in [s.path] + ([s.path[:-4] + "_b.csv"] if last else []):
            if not s.wait: return
            try: add_csv(p, s.hdr, s.wait); s.wait = []
            except OSError as e: print("書けない:", os.path.basename(p), repr(e)[:100], flush=True)
def pip(name, rate=None):   # 為替は 1 pip。暗号資産は、値の 1 万分の 1
    p = name.split("|")[0]; return rate * 1e-4 if p in COIN else 0.01 if p.endswith("JPY") else 0.0001
def dist(name, rate, strike): return (strike - rate if name.split("|")[4] == "HIGH" else rate - strike) / pip(name, rate)   # 線までの距離(pip)。上は 線 − 値、下は 値 − 線
class Quotes:
    """配信された線と値を、契約ごとに 10 秒ずつまとめる(中央値・最小・最大・数)。最初の 1 件は形を見るためにそのまま残す。
    half_med = 上の線と下の線の間隔の半分(値と線は一緒に更新されないことがあるので、ずれはこちらで見る)。hl_med = 線と、素の上下(HIGHLOW)の値との距離。
    ticks = 銘柄ごとに 1 秒 1 つ(その秒に最後に届いた、素の上下の値)。fast = 買う前後と判定の前後(QUICK)だけ、届いた全部(値と線)。offer = 短期の全部の契約の倍率と受付の時刻。
    clock() = この PC の時計が業者より何秒進んでいるか(届いた時刻 − 値に付いてくる時刻、の直近 90 秒で一番小さいもの。通信の 0.1 秒を引く)。"""
    HDR = ["day", "window", "t_jst", "contract", "n", "rate_med", "dist_med", "dist_min", "dist_max", "half_med", "hl_med", "payout", "status"]; THD = ["recv_utc", "asset", "rate", "rate_at", "n"]; FHD = ["recv_utc", "contract", "rate", "rate_at", "strike"]
    def __init__(s, kind, log, out=None, day=None, ticks=True, fast=False):
        s.kind, s.log, s.keep, s.quick, s.noline, s.b, s.last, s.raw, s.n, s.line, s.ticks, s.seen_at, s.offer, s.offs, s.fast, s.pay, s.ready, s.odd, s.other, s.done, s.out, s.day = kind, log, ticks, QUICK.get(kind, []) if fast else [], 0, {}, {}, {}, 0, {}, {}, {}, {}, [], [], {}, False, 0, {}, now(), out, day
        s.sink = {k: Sink(os.path.join(out, f"short_{k}_demo_{day:%Y%m%d}_{kind}.csv"), h) for k, h in (("quotes", s.HDR), ("ticks", s.THD), ("fast", s.FHD))} if out else {}
    def on_offer(s, fr, t=None):
        """倍率の一覧(contracts)の 1 行。短期(FD)だけ、新しいほうを残す。"""
        if not isinstance(fr, dict) or fr.get("stream") != "contracts" or fr.get("type") not in ("update", "snapshot_complete", "subscribed"): return False
        c = obj(obj(fr.get("values")).get("contract")); name = str(c.get("name") or "")
        if name.count("|") == 4 and name.split("|")[1] == "FD": s.offer[name] = (c.get("payout_multiplier"), c.get("status"), c.get("open_time"), c.get("cutoff_time"))
        return True
    def offer_rows(s, day, t):
        o = {}
        for name, v in s.offer.items(): p, _, d, ty, side = name.split("|"); o.setdefault((p, d, ty), {})[side] = v
        g = lambda x, i: (x or (None,) * 4)[i]; return [[day, s.kind, t, *k, g(v.get("HIGH"), 0), g(v.get("LOW"), 0)] + [g(v.get("HIGH") or v.get("LOW"), i) for i in (1, 2, 3)] for k, v in sorted(o.items())]
    def pays(s):
        """いまの倍率の一覧を 1 回分、表に足す(t_jst = 書いた時刻)。"""
        z = s.offer_rows(s.day, now().strftime("%H:%M")); z and Sink(os.path.join(s.out, f"short_payouts_demo_{s.day:%Y%m%d}_{s.kind}.csv"), OHDR).add(z, True); return z
    def on(s, fr, t=None):
        if not isinstance(fr, dict) or fr.get("stream") != "contract_data" or fr.get("type") != "update": return False
        v = obj(fr.get("values")); c = obj(v.get("contract")); name = str(c.get("name") or re.sub(r"\|20\d\d_.*$", "", str(fr.get("key", "")))); a = obj(v.get("asset")); b = jload(v.get("barrier_strikes")) or []; t = t or now()
        if s.raw.get(name, 0) < 1: s.raw[name] = s.raw.get(name, 0) + 1; s.log.write("cd_raw", fr)
        try: rate = float(a["rate"])
        except (KeyError, TypeError, ValueError): return False
        if name.count("|") < 4: return False
        try: strike = float(b[0]["strike"])
        except (KeyError, IndexError, TypeError, ValueError): strike = None if name.split("|")[3] != "HIGHLOW" else rate   # 素の上下の線は、いまの値そのもの
        side = name.rsplit("|", 1)[0]; s.line[name] = (t, strike); s.n += 1; hi, lo = s.line.get(side + "|HIGH"), s.line.get(side + "|LOW"); half = abs(hi[1] - lo[1]) / 2 / pip(name, rate) if hi and lo and None not in (hi[1], lo[1]) and abs((hi[0] - lo[0]).total_seconds()) <= 3 else None
        p, _, dur, ty = name.split("|")[:4]; plain = name.split("|")[1] == "FD" and ty == "HIGHLOW"; s.pay[name] = c.get("payout_multiplier")
        if plain:
            at = str(a.get("timestamp", "")); s.last[p] = (rate, at); s.seen_at[p] = t; u = t.astimezone(UTC); k = (u.replace(microsecond=0), p); iso = u.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]; s.ticks[k] = [iso, p, a["rate"], at, s.ticks[k][4] + 1 if k in s.ticks else 1]
            try: s.offs.append((t, (u - dt.datetime.fromisoformat(at.replace("Z", "+00:00"))).total_seconds()))
            except (ValueError, TypeError): pass
            if len(s.offs) > 4000: s.offs = s.offs[-2000:]
        if any(f <= (t.hour, t.minute, t.second) < g and (d is None or plain and dur == d) for f, g, d in s.quick): s.fast.append([t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3], name, a["rate"], a.get("timestamp"), strike])
        if strike is None: s.noline += 1; return True
        hl = dist(name, s.last[p][0], strike) if not plain and p in s.last and abs((t - s.seen_at[p]).total_seconds()) <= 3 else None
        k = (name, t.replace(second=t.second - t.second % BUCKET, microsecond=0)); s.b.setdefault(k, []).append((rate, dist(name, rate, strike), c.get("payout_multiplier"), c.get("status"), half, hl)); return True
    def clock(s):
        x = s.offs[-2000:]; t = now(); y = [d for a, d in x if (t - a).total_seconds() <= 90]; return round(min(y) - 0.1, 2) if y else None
    def rows(s, until=None):
        o = []
        for (name, t) in sorted((k for k in list(s.b) if until is None or k[1] <= until), key=lambda q: (q[1], q[0])):
            x = s.b.pop((name, t)); d = [y[1] for y in x]; h, e = ([y[i] for y in x if y[i] is not None] for i in (4, 5)); o.append([t.date(), s.kind, t.strftime("%H:%M:%S"), name, len(x), round(statistics.median(y[0] for y in x), 5), round(statistics.median(d), 2), round(min(d), 2), round(max(d), 2), round(statistics.median(h), 2) if h else None, round(statistics.median(e), 2) if e else None, x[-1][2], x[-1][3]])
        return o
    def flush(s, last=False):
        """終わった分から順に書く(途中で止まっても、そこまでは残る)。"""
        t = now()
        if not s.sink or not last and (t - s.done).total_seconds() < FLUSH: return
        s.done = t; s.sink["quotes"].add(s.rows(None if last else t - dt.timedelta(seconds=BUCKET + 3)), last); ks = sorted(k for k in list(s.ticks) if last or k[0] <= t - dt.timedelta(seconds=3)); z = [s.ticks.pop(k) for k in ks]; s.sink["ticks"].add(z if s.keep else [], last); f, s.fast = s.fast, []; s.sink["fast"].add(f, last)
class Minutes(Quotes):
    """暗号資産の業者の値を、分の頭から 0・2・5・10・30 秒たった時点で(= その時に画面に出ている、最後に届いた値)、銘柄ごとに 1 分 1 行で残す。
    書いている間のファイル名は「~」で始める(to_sync.py が途中のファイルを何度も送らないように)。終わったら finish() で名前を直す。10 秒より長く届いていない時点は空欄。"""
    OFF = (0, 2, 5, 10, 30); MHDR = ["minute_utc", "asset", "r0", "r2", "r5", "r10", "r30", "age0_ms", "n", "clock_off_s"]
    def __init__(s, kind, log, out, day): super().__init__(kind, log); s.name = f"short_min_demo_{day:%Y%m%d}.csv"; s.out, s.day, s.st, s.wrote, s.early = out, day, {}, 0, False; s.file = Sink(os.path.join(out, "~" + s.name), s.MHDR)
    def on(s, fr, t=None):
        if not isinstance(fr, dict) or fr.get("stream") != "contract_data" or fr.get("type") != "update": return False
        v = obj(fr.get("values")); c, a = obj(v.get("contract")), obj(v.get("asset")); name = str(c.get("name") or fr.get("key", "")).split("|"); t = t or now()
        if len(name) < 5 or name[1] != "FD" or name[3] != "HIGHLOW" or not a.get("rate"): return False
        p = name[0]; z = s.st.get(p); s.n += 1
        try: s.offs.append((t, (t - dt.datetime.fromisoformat(str(a.get("timestamp", "")).replace("Z", "+00:00"))).total_seconds()))
        except (ValueError, TypeError): pass
        if len(s.offs) > 4000: s.offs = s.offs[-2000:]
        if z is None: s.st[p] = dict(rate=a["rate"], at=t, m=t.replace(second=0, microsecond=0) + dt.timedelta(minutes=1), i=0, row=[], n=1); return True
        while z["m"] + dt.timedelta(seconds=s.OFF[z["i"]]) < t:   # この値が届く前に過ぎた時点には、前の値を入れる
            q = z["m"] + dt.timedelta(seconds=s.OFF[z["i"]]); age = (q - z["at"]).total_seconds(); z["row"].append(z["rate"] if age <= 10 else None)
            if z["i"] == 0: z["age"], z["cnt"], z["n"] = round(age * 1000), z["n"], 0
            z["i"] += 1
            if z["i"] == len(s.OFF):
                if any(x is not None for x in z["row"]): s.file.add([[z["m"].astimezone(UTC).strftime("%Y-%m-%dT%H:%M"), p, *z["row"], z["age"], z["cnt"], s.clock()]]); s.wrote += 1
                z.update(i=0, row=[], m=z["m"] + dt.timedelta(minutes=1))
                if (t - z["m"]).total_seconds() > 120: z["m"] = t.replace(second=0, microsecond=0) + dt.timedelta(minutes=1)   # 長く切れていた時は、次の分から
        z.update(rate=a["rate"], at=t); z["n"] += 1; return True
    def flush(s, last=False):
        """倍率の一覧を、届き始めて 2 分後に 1 回書いておく(朝 4:50 の前に PC が止まっても、その日の分が残るように)。暗号資産の行がまだ無ければ(一覧の途中で切れた時)、頼み直しが届く 13 分後まで待つ。終わりにもう 1 回、main が書く。"""
        if not s.offer: s.done = now()
        elif not s.early and (now() - s.done).total_seconds() >= (120 if all(f"{p}|FD|5M|HIGHLOW|{x}" in s.offer for p in COIN for x in ("HIGH", "LOW")) else 780): s.early = True; s.pays()
    def finish(s):
        """「~」のファイルを、送ってよい名前に移す。見出しと行が全部そろっていれば、名前を直すだけ。電源が落ちて書きかけになったものと、同じ日のファイルがもうある時は、そろっている行だけを見出しつきのファイルに足す。"""
        s.file.add([], True); head = ",".join(s.MHDR)
        def read(p):
            with open(p, encoding="utf-8-sig", errors="replace") as g: t = g.read(); return "\x00" not in t, t.replace("\x00", "\n").splitlines()   # NUL の塊は行の切れ目と見る(前後の行をくっつけない)
        for f in sorted(x for x in os.listdir(s.out) if re.fullmatch(r"~short_min_demo_\d{8}(_b)?\.csv", x)):
            a, b = os.path.join(s.out, f), os.path.join(s.out, f[1:])
            try:
                clean, z = read(a); good = [x for x in z if x != head and x.count(",") == len(s.MHDR) - 1]
                if clean and z[:1] == [head] and len(good) == len(z) - 1 and not os.path.exists(b): os.replace(a, b); continue
                have = set(read(b)[1]) if os.path.exists(b) else set(); new = [x.split(",") for x in good if x not in have]
                if new: add_csv(b, s.MHDR, new)
                os.remove(a)
            except (OSError, ValueError) as e: print("名前を直せない:", f, repr(e)[:100], flush=True)
async def watch(key, q, log, until, names):
    """線と値を読むだけ。切れたら 3 秒おいてつなぎ直す(続けて切れる時は、60 秒まで間をのばす。買う窓は 10 秒まで)。"""
    import websockets
    asked = None; hdr = {"Authorization": "Bearer " + key}; wait = 3; left = lambda: (until - now()).total_seconds()
    while now() < until:
        try:
            try: conn = websockets.connect(WSS, additional_headers=hdr, open_timeout=15, ping_interval=20, max_size=None)
            except TypeError: conn = websockets.connect(WSS, extra_headers=hdr, open_timeout=15, ping_interval=20, max_size=None)
            async with conn as ws:
                first = json.loads(await asyncio.wait_for(ws.recv(), 20))
                if first.get("type") != "ready": log.write("ws_first", first); raise ConnectionError("ready でない")
                q.ready = True
                for i, n in enumerate(names): await ws.send(json.dumps({"type": "subscribe", "reqId": str(i + 1), "stream": "contract_data", "contract": n}))
                need = not q.offer or getattr(q, "kind", "") == "wk"   # 倍率の一覧。値の購読を先に済ませてから 1 回だけ。1 日中つなぐ土日は、つなぎ直した後にも頼む(終わりに書く一覧が、切れる前の古いものにならないように)。ただし 10 分に 1 回まで(頼むたびに切られる時に、つなぎ直しを繰り返して分ごとの記録まで失わないように)
                while now() < until:
                    if need and (asked is None or getattr(q, "kind", "") != "wk" or (now() - asked).total_seconds() >= ASK): need, asked = False, now(); await ws.send(json.dumps({"type": "subscribe", "reqId": "offer", "stream": "contracts"}))
                    q.flush()
                    try: raw = await asyncio.wait_for(ws.recv(), min(5, max(0.1, left())))
                    except asyncio.TimeoutError: continue
                    try: fr = json.loads(raw)
                    except ValueError: continue
                    wait = 3
                    try: used = q.on_offer(fr) or q.on(fr); why = "読めない"
                    except Exception as e: used, why = False, repr(e)[:200]   # 見たことの無い形。つなぎ直さず、その 1 件だけ飛ばす
                    if used or not isinstance(fr, dict) or fr.get("type") == "subscribed": continue
                    if fr.get("type") != "update":
                        k = str(fr.get("type"))[:40]; q.other[k] = q.other.get(k, 0) + 1
                        if q.other[k] <= 20 and len(q.other) <= 50: log.write("ws_other", fr)   # 種類ごとに最初の 20 件(1 日中つなぐ土日に大きくなりすぎず、めずらしい知らせは残るように)
                        continue
                    q.odd += 1
                    if q.odd <= 5: log.write("odd", {"why": why, "frame": fr})   # 最初の 5 件だけ、そのまま残す
        except Exception as e: forget(WSS); log.write("error", "ws " + repr(e)[:200]); await asyncio.sleep(max(0, min(wait, left()))); wait = min(10 if getattr(q, "kind", "") in PLAN else 60, wait * 2)
def take(lock_dir, day, pair, dur):
    try: os.close(os.open(os.path.join(lock_dir, f"short_{day}_{pair}_{dur}.lock"), os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return True
    except FileExistsError: return False
def held_high(day):
    """9:55 をまたいで「上」を持つ(かもしれない)通貨を、to_live.py の脚の表から拾う(買えたかどうかは見ない)。読めなければ None(= 買わない)。"""
    try: m = live(); t = dt.datetime(day.year, day.month, day.day, 9, 55, tzinfo=JST); return {x["pair"] for x in list(m.due_legs(day)) + [y for y in m.DEMO_LEGS if m.is_due_today(y, day)] if x["sel"] == "HIGH" and m.jst(day, x["entry"]) < t < m.judge_utc(x, day)}
    except Exception as e: print("脚の表が読めない:", repr(e)[:120]); return None
def nkd_done(out, day):
    """同じ鍵で 9:55 に出る、もう 1 つのお試しの脚(AUDJPY_NKD)の注文が済んだか(to_live.py が書く)。印のファイルは注文の表の後に書かれるので、表を Excel で開いていて印まで進めなかった日のために、先に書かれる記録も見る。"""
    try:
        if "AUDJPY_NKD" in json.load(open(os.path.join(out, "_diag", "live_demo_extra.json"), encoding="utf-8")).get(str(day), {}): return True
    except Exception: pass
    try: return any('"demo_extra"' in x and '"AUDJPY_NKD"' in x for x in open(os.path.join(out, f"live_demo_{day:%Y%m%d}.jsonl"), encoding="utf-8", errors="replace"))
    except OSError: return False
def nkd_due(day):
    """その日に AUDJPY_NKD の予定があるか(to_live.py の脚の表)。読めなければ、あるものとして待つ。"""
    try: m = live(); return any(x["id"] == "AUDJPY_NKD" and m.is_due_today(x, day) for x in m.DEMO_LEGS)
    except Exception: return True
def buy_all(key, q, log, out, day, sleep=time.sleep, kind="fix", res=None):
    """決めた本数(PLAN)を 1.2 秒おきに 1 本ずつ。戻り値 = 注文ごとの記録(1 本ごとに表にも書く)。断られた時だけ、列の後ろに回して出し直す(終わりの時刻まで)。"""
    res = [] if res is None else res; orders, t_from, t_until = PLAN[kind]; at = lambda x: dt.datetime(day.year, day.month, day.day, *x, tzinfo=JST); table = Sink(os.path.join(out, "short_trades_demo.csv"), THDR)
    while now() < at(t_from) - dt.timedelta(seconds=2): sleep(min(1, max(0.005, (at(t_from) - dt.timedelta(seconds=2) - now()).total_seconds())))
    held = held_high(day) if kind == "fix" else set(); off = q.clock()
    def fresh():   # つないだ直後の 1 件は古いことがあるので、2 秒ぶん見てから決める
        z = [a for a, _ in q.offs[-2000:] if (now() - a).total_seconds() <= 90]; return not z or (now() - z[0]).total_seconds() >= 2
    while (off is None or abs(off) > MAX_OFF or not fresh()) and now() < at(t_until): sleep(0.2); off = q.clock()   # 起動やつなぎ直しが遅れて、まだ値が届いていない時と、古い値しか届いていない時は待つ
    if held is None: log.say("反対向きの確かめができない → 買わない"); log.write("skip", "legs"); return res
    if off is None or abs(off) > MAX_OFF: log.say("値が届かず、業者の時計との差が分からない → 買わない" if off is None else f"業者の時計との差が {off} 秒 → 買わない(PC の時計を合わせてください)"); log.write("skip", {"clock": off}); return res
    if held: log.say("反対向きの脚がある通貨は買わない:", sorted(held)); log.write("skip", sorted(held))
    broker = lambda: now() - dt.timedelta(seconds=off); lim = at(t_until); queue = []; locks = os.path.join(out, "_diag", "locks"); prop = False; names = {k: list(v) for k, v in ORDER_DUR.items()}
    while broker() < at(t_from): sleep(min(0.2, max(0.005, (at(t_from) - broker()).total_seconds())))
    if kind == "fix" and nkd_due(day):   # 注文どうしは 0.5 秒以上あける決まり。もう 1 つのお試しの脚が済むまで待つ(仲値の記録は 9:55:10 と 9:55:20。同じ作りの脚の記録 31 回のうち 7 回は、9:55:22〜9:56:02 にあたる遅さだった)。済まない日は、ぶつからないように買わない
        while broker() < at((9, 56, 5)) and not nkd_done(out, day): sleep(0.2)
        if not nkd_done(out, day): log.say("もう 1 つのお試しの脚(9:55 の AUDJPY)の注文が済まない → 買わない"); log.write("skip", "nkd"); return res
        sleep(0.6)
    if broker() >= lim: log.say("%02d:%02d:%02d を過ぎている → 買わない" % t_until); return res
    for p, d in orders:
        if p in held: continue
        if take(locks, day, p, d): queue.append([p, d, 0, "", {}, None])
        else: log.say(p, d, "は、今日もう出している → 飛ばす")
    def put(r): res.append(r); table.add([[day, kind, r["pair"], r["dur"], r["n"], r["send"].strftime("%H:%M:%S.%f")[:-3] if r["send"] else None, off, r["ms"], r["http"], "/".join(map(str, r["codes"])), int(r["ok"]), r["trade"], *r["seen"], r["pay"], r["strike"], r["tt"], r["ct"], r["note"]]])
    blank = dict(send=None, ms=None, http=None, ok=False, codes=[], trade="", strike=None, seen=(None, ""), pay=None, tt=None, ct=None)
    while queue:
        x = q.clock(); off = off if x is None or abs(x) > MAX_OFF else x   # 新しい値が届くほど正しくなる。終わりの時刻も、いつも新しいほうで見る
        if broker() >= lim: break
        if stopped(HERE, os.path.dirname(out), out): log.say("short_off がある → ここで止める"); break
        i = next((i for i, v in enumerate(queue) if v[5] is None or v[5] <= now()), None)
        if i is None: sleep(0.2); continue   # 残りは全部、間をおいている所
        # n = 何回出したか、w = 次に使う名前、ng = 名前ごとの「名前違いかもしれない断り」の数、最後 = これより前には出さない時刻
        p, d, n, w, ng, _ = queue.pop(i); nm = names.get(d, [d]); dur = w if w in nm else nm[0]; name = f"{p}|FD|{dur}|HIGHLOW|LOW"; t = now(); body = {"contract": name, "amount": AMOUNT, "order_type": "market"}
        if prop: body["order_properties"] = {"expiration_time": (broker().astimezone(UTC) + dt.timedelta(seconds=SECS[d])).strftime("%Y-%m-%dT%H:%M:%SZ")}
        seen, pay = q.last.get(p, (None, "")), q.pay.get(f"{p}|FD|{d}|HIGHLOW|LOW"); st, r = rest("/trading/buy", key, body); r = r if isinstance(r, dict) else {}; ms = round((now() - t).total_seconds() * 1000); x = r.get("data") or {}; op = x.get("order_properties") or {}; ok = r.get("status") == "success"; c = [] if isinstance(st, int) and st >= 500 else codes(r); unsent = not ok and not c and str(r.get("error") or "").startswith("URLError(")
        log.write("buy", {"req": body, "http": st, "ms": ms, "clock": off, "body": r}); note = "" if ok or c else "送れなかった" if unsent else f"受け付けられなかった(http {st})" if isinstance(st, int) and 400 <= st < 500 else "返事なし(買えたか不明)"   # 5xx は、断りの番号が付いていても、注文は通っているかもしれない → 返事なしと同じ(出し直さない)
        put(dict(pair=p, dur=d, n=n + 1, send=t, ms=ms, http=st, ok=ok, codes=c, trade=str(x.get("trade")) if ok else "", strike=op.get("strike"), seen=seen, pay=pay, tt=x.get("trading_time"), ct=x.get("close_time"), note=(note + (" 判定の時刻の欄つき" if prop else "")).strip()))
        log.say(p, d, "買えた" if ok else f"断られた {c}" if c else note, "建値", op.get("strike"))
        if ok: names[d] = [dur]   # 通った名前だけを、この後も使う
        again = lambda w, at_once=False, wait=None: queue.insert(0 if at_once else len(queue), [p, d, n + 1, w, ng, wait]); other = next((x for x in nm if x != dur and ng.get(x, 0) < 2), None)
        if unsent: forget(BASE); again(dur)   # 業者に届いていない(名前が引けない・つながらない)時だけ、出し直す。返事が無い時は、買えているかもしれないので出し直さない
        elif not ok and c:
            if 103 in c and not prop: prop = True; again(dur, True)   # 判定の時刻の欄が要ると言われた時だけ、付けて出し直す
            elif set(c) & {213, 214}: again(dur)   # 名前は通っている
            elif set(c) & RETRY: again(other or dur)   # 216(処理できない)などは、名前違いでも出るかもしれないので、次はもう 1 つの名前で
            elif not set(c) & GIVE_UP:   # 227(いまは取引できない)と、分からない断り: 名前違いか一時の断りか分からない。まだ試していない名前はすぐ試し、名前ごとに 2 回まで続けて試す(1 回だけの断りで、正しい名前を捨てない)。それでもだめなら、15 秒おきに 1 回ずつ
                ng[dur] = ng.get(dur, 0) + 1; w = other or (dur if ng[dur] < 2 else None)
                if w: again(w, w != dur and w not in ng)
                else: again(nm[(nm.index(dur) + 1) % len(nm)], wait=now() + dt.timedelta(seconds=15))
        elif not ok and st == 429: again(dur)   # 受け付けられていない
        elif not ok and len(nm) > 1 and dur == nm[0]: names[d] = nm[1:] + nm[:1]   # 返事なし。この通貨は出し直さず、次の通貨は、もう 1 つの名前から試す(名前違いに 5xx で答えられても、残りが全部だめにならないように)
        sleep(max(0.6, GAP - (now() - t).total_seconds()))
    for p, d, n, *_ in queue: put(dict(blank, pair=p, dur=d, n=n, note="時間切れ" if broker() >= lim else "止めた"))
    table.add([], True); return res
OHDR = ["day", "window", "t_jst", "asset", "dur", "type", "payout_high", "payout_low", "status", "open_time", "cutoff_time"]
THDR = ["day", "window", "pair", "dur", "try", "send_jst", "clock_off_s", "resp_ms", "http", "codes", "ok", "trade_id", "seen_rate", "seen_at", "payout_seen", "strike", "trading_time", "close_time", "note"]
RHDR = ["trade_action_id", "contract", "amount", "payout_multiplier", "strike", "expiration_strike", "income", "status", "state", "start_time", "expiration_time"]
def seen_ids(path):
    """もう書いてある取引の番号(1 列目)。Excel で保存し直すと文字の種類や見出しの前の印が変わるので、見出しは当てにしない(行が見出しでも、無害)。途中で切れた行は「まだ無い」と数えて、もう 1 回書く(同じ番号が 2 行あっても、数える時は 1 回)。"""
    try:
        with open(path, "rb") as f: t = f.read().decode("utf-8-sig", "replace")
    except OSError: return set()
    z = [x.replace("\x00", "").split(",") for x in t.splitlines()]; return {x[0].strip().strip('"') for x in z if len(x) >= len(RHDR) and len(x[len(RHDR) - 1].strip().strip('"')) >= 19} - {""}
def results(key, log, out, res, sleep=time.sleep):
    """判定が終わったら履歴を読み、短期の契約の終わった行を、まだ無い分だけ short_results_demo.csv に足す(直近 26 時間。前の回に書けなかった分と、返事が無かった注文も拾う)。戻り値 = (足した数, 買えたのに履歴にまだ無い数)。"""
    path = os.path.join(out, "short_results_demo.csv"); sent = [r for r in res if r["send"]]; want = {r["trade"] for r in res if r["ok"]}; added = 0
    if sent:
        end = max(r["send"] + dt.timedelta(seconds=SECS[r["dur"]]) for r in sent) + dt.timedelta(seconds=30)
        while now() < end: sleep(min(5, max(0.1, (end - now()).total_seconds())))
    have = seen_ids(path) | seen_ids(path[:-4] + "_b.csv"); f = lambda z: z.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for k in range(4):
        st, h = rest("/history/trades", key, {"reportFromTime": f(now() - dt.timedelta(hours=26)), "reportToTime": f(now())}); rows = ((h.get("data") or {}).get("results") or []) if isinstance(h, dict) else []
        new = [x for x in rows if isinstance(x, dict) and str(x.get("status")).lower() == "closed" and str(x.get("trade_action_id")) not in have and ("|FD|" in str(x.get("contract")) or str(x.get("trade_action_id")) in want)]
        if new: log.write("history", new); Sink(path, RHDR).add([[x.get(c) for c in RHDR] for x in new], True); have |= {str(x.get("trade_action_id")) for x in new}; added += len(new)
        if k == 0 and st != 200: log.write("history_http", {"http": st, "body": h})
        if want <= have and st == 200: break
        sleep(20)
    return added, len(want - have)
def pay_table(pays):
    """いまの倍率を、種類ごとに 1 枚の表で画面に出す(上と下で違う時は 上/下)。"""
    ds = ["15S", "30S", "1M", "3M", "5M"]; v = {(r[3], r[5], r[4]): str(r[6]) if r[6] == r[7] or r[7] is None else f"{r[6]}/{r[7]}" for r in pays}
    for ty, label in (("HIGHLOW", "素の上下"), ("SPREAD", "スプレッド型")):
        ps = sorted({k[0] for k in v if k[1] == ty})
        if ps: print(f"いまの倍率({label}) 銘柄 / " + " / ".join(ds)); [print("  %-7s" % p, " ".join("%6s" % v.get((p, ty, d), "-") for d in ds)) for p in ps]
def keep_awake():
    if os.name != "nt": return
    try: import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    except Exception: pass
def stopped(*dirs): return any(f.lower().startswith("short_off") for x in dirs if os.path.isdir(x) for f in os.listdir(x))
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--window", choices=["fix", "noon", "ldn", "crypto", "wk"]); ap.add_argument("--check", action="store_true"); a = ap.parse_args(argv); key = os.environ.get("THEOPTION_API_KEY", "").strip(); kind = a.window or "check"; t = now()
    if not key: print("お試しの鍵(THEOPTION_API_KEY)が無い"); return 2
    if jwt_iss(key) != "TheOptionDemo": print("鍵がお試し用ではない → 何もしない"); return 3
    if t.date() > LAST[kind]: print("実測の期間が終わった → 何もしない"); return 7
    cfg = config(); base = os.environ.get("THEOPTION_OUT") or cfg.get("out") or os.path.join(HERE, "out")
    me = machine_ok(cfg, base)
    if not me: print("機械の役割が読めない → 何もしない" if me is None else "お試し口座を動かしている自宅の PC ではない → 何もしない"); return 10 if me is None else 6
    if kind == "check": w = (t, t + dt.timedelta(seconds=20))
    else:
        w = window(kind, t)
        if not w: print("時間を過ぎている"); return 0
        wd = w[0].astimezone(UTC).weekday() if kind == "ldn" else w[0].weekday()
        if wd >= 5 and kind not in ("crypto", "wk") or wd < 5 and kind == "wk": print("曜日が違う"); return 0
        if (w[0] - t).total_seconds() > 1800: print("始まりまで 30 分より長い → 終わる"); return 0
    out = os.path.join(base, "standby"); os.makedirs(os.path.join(out, "_diag", "locks"), exist_ok=True); live().install_dns_fallback(out); keep_address(); w = (now(), now() + dt.timedelta(seconds=20)) if kind == "check" else w; day = w[0].date(); log = Log(os.path.join(out, f"short_demo_{day:%Y%m%d}.jsonl")); keep_awake()
    fixday = kind == "fix" and is_fix_day(day); buy = day >= FIRST_BUY and not stopped(HERE, base, out) and (kind == "crypto" or fixday and day.weekday() not in (0, 2)); log.say(f"to_short v{VERSION} {kind} {w[0]:%H:%M:%S}〜{w[1]:%H:%M:%S}", "買う日" if buy else "読むだけ")
    while now() < w[0]: time.sleep(min(5, max(0.05, (w[0] - now()).total_seconds())))
    if kind == "wk": q = Minutes(kind, log, out, day); q.finish()
    else: q = Quotes(kind, log, out, day, ticks=buy or kind in ("crypto", "ldn"), fast=kind == "fix" and fixday or kind == "crypto" and buy)
    R = []; th = threading.Thread(target=buy_all, args=(key, q, log, out, day), kwargs=dict(kind=kind, res=R), daemon=True) if buy else None; th and th.start()
    asyncio.run(watch(key, q, log, w[1], NAMES[kind])); th and th.join(60); pays = q.pays()
    if kind == "wk": q.finish(); log.say("分ごとの記録", q.wrote, "行")
    else: q.flush(True)
    log.say("届いた値", q.n, "件・線の無い値", q.noline, "件・読めない形", q.odd, "件・倍率", len(pays), "行・時計の差", q.clock(), "秒")
    if kind == "check":
        pay_table(pays); off = q.clock()
        if off is not None and abs(off) > MAX_OFF: print(f"注意: この PC の時計が、業者と {off} 秒ずれています。このままだと、記録だけで買いません。Windows の設定で時刻を同期してください。")
    if kind == "noon" and day > FIRST_BUY: log.say("前の回の残りの結果", results(key, log, out, [])[0], "行")   # 履歴に出るのが遅れた取引を、昼にもう 1 回だけ拾う
    if buy: n, miss = results(key, log, out, R); log.say("注文", sum(1 for r in R if r["send"]), "回・買えた", sum(r["ok"] for r in R), "本・結果", n, "行" + (f"・履歴にまだ無い {miss} 本" if miss else ""))
    return 0 if q.n else 8 if q.odd or pays else 4 if q.ready else 5
if __name__ == "__main__": sys.exit(main())
# end
