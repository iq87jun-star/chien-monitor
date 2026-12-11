"""IG 証券 2 時間物の合図を、回の開始直後に Discord へ知らせる(発注はしない。IG のサイトには触れない)。
  07:00 の回(NY 17:00 開始): USDJPY 直前 4 時間に上げ → LOW / GBPJPY 直前 1 時間に大きく上げ → LOW / GBPUSD 直前 1 時間に大きく下げ → HIGH
  05:00 の回(NY 15:00 開始、参考): USDJPY・GBPJPY・AUDJPY 直前 4 時間に下げ → HIGH
フィルター: 回のある日だけ(NY 月〜木)/ ゴトー日(USDJPY・GBPJPY の LOW は見送り候補)/ 英国と米国の夏時間がずれる週は注意書き /
           合図の線まで 3 pip 以内は「際どい」として知らせる / 価格が古ければ判定しない。
判定の時刻: 07:00 の回は 06:50、05:00 の回は 04:58 の価格で見込みを出し、「開始時に IG の現在値がこの線より上 / 下なら有効」を添える
           (NY 17:00 の直前は Yahoo の値がスプレッドの拡大で低く出るので、最後の確認は IG の画面の現在値でしてもらう)。
価格: Yahoo の 1 分足(USDJPY=X など)。「大きく」の基準は紙上記録がためている gbpjpy_1h_moves.csv / gbpusd_1h_moves.csv の直近 60 回の中央値。
値段の目安: 行使価格ごとの理論値(直近 60 回の 2 時間の値動きから)から 10 ポイント不利までなら可、と表示する。
送り先: 環境変数 IG_DISCORD_WEBHOOK(無ければ THEOPTION_DISCORD_WEBHOOK)。discord.com のウェブフック以外には送らない。
使い方:
  python3 ig_notify.py            今が回の開始の前後(60 分前〜5 分後)なら、判定の時刻まで待ち、合図の見込みか際どい通貨があれば送る
  python3 ig_notify.py --dry-run  送らずに文面を表示    --always 合図なしでも送る    --round 07(または 05、07,05)その回だけ    --at 2026-12-10T22:00:20Z  その時刻として判定(試験用)
"""
import os, sys, json, math, time, calendar, statistics, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
NY, JST, LON, UTC = ZoneInfo("America/New_York"), ZoneInfo("Asia/Tokyo"), ZoneInfo("Europe/London"), dt.timezone.utc
H1 = dt.timedelta(hours=1)
MARGIN = 10.0   # 理論値からこのポイントまで不利なら可

def yahoo(sym, interval, rng):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s%%3DX?interval=%s&range=%s" % (sym, interval, rng)
    last = None
    for i in range(4):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
            q = r["indicators"]["quote"][0]
            return [(t, o, c) for t, o, c in zip(r["timestamp"], q["open"], q["close"]) if o and c]
        except Exception as e:
            last = e; time.sleep(3 + 3 * i)
    raise RuntimeError("価格を取れない %s: %s" % (sym, last))

def price_before(bars, t, max_age=180):
    """t の直前の 1 分足の終値。max_age 秒より古ければ None。"""
    ts = t.timestamp(); best = None
    for b in bars:
        if b[0] < ts: best = b
        else: break
    if best is None or ts - best[0] > max_age + 60: return None
    return best[2]

def hourly_stats(sym, ny_hour, lookback_h, now):
    """直近 60 回(NY 月〜木)の: 直前 lookback_h 時間の値動きの絶対値の中央値、2 時間の値動きの標準偏差。"""
    bars = yahoo(sym, "1h", "6mo"); o = {}
    for t, op, cl in bars:
        k = dt.datetime.fromtimestamp(t, UTC).replace(minute=0, second=0, microsecond=0); o.setdefault(k, op)
    mv, r2 = [], []
    d = now.astimezone(NY).date() - dt.timedelta(days=1)
    while len(mv) < 60 and d > now.astimezone(NY).date() - dt.timedelta(days=170):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, ny_hour, tzinfo=NY).astimezone(UTC)
            a, q, b = o.get(s), o.get(s - lookback_h * H1), o.get(s + 2 * H1)
            if a and q: mv.append(abs(math.log(a / q)))
            if a and b: r2.append(math.log(b / a))
        d -= dt.timedelta(days=1)
    if len(mv) < 30 or len(r2) < 30: raise RuntimeError("履歴が足りない " + sym)
    return statistics.median(mv), statistics.pstdev(r2)

def gotobi(d):
    last = calendar.monthrange(d.year, d.month)[1]; s = set()
    for t in (5, 10, 15, 20, 25, last):
        x = dt.date(d.year, d.month, t)
        while x.weekday() >= 5: x -= dt.timedelta(days=1)
        s.add(x)
    return d in s

N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))

def guide(a, sig, side, pip):
    """行使価格が現在値から −2〜+2 pip のときの、受けてよい値段の目安。"""
    out = []
    for off in (-2, -1, 0, 1, 2):
        fair = 100 * N(math.log(a / (a + off * pip)) / sig)
        v = fair - MARGIN if side == "LOW" else fair + MARGIN
        out.append("%+d pip → %s %.0f %s" % (off, "売値" if side == "LOW" else "買値", max(0, min(100, v)), "以上" if side == "LOW" else "以下"))
    return " / ".join(out)

RULES = {17: [("USDJPY", 4, "LOW", None, True), ("GBPJPY", 1, "LOW", "gbpjpy_1h_moves.csv", True), ("GBPUSD", 1, "HIGH", "gbpusd_1h_moves.csv", False)],
         15: [("USDJPY", 4, "HIGH", None, False), ("GBPJPY", 4, "HIGH", None, False), ("AUDJPY", 4, "HIGH", None, False)]}
LEAD = {17: 600, 15: 120}    # 開始の何秒前の価格で見込みを出すか(NY 17:00 の直前は Yahoo の値がスプレッドの拡大で低く出るため 10 分前)
NEAR = 3.0                   # 基準までこの pip 以内なら「際どい」として知らせる
HERE = os.path.dirname(os.path.abspath(__file__))

def threshold(fname):
    """「大きく」の基準 = 紙上記録(Dukascopy の中値)がためている直近 60 回の値動きの中央値(対数)。"""
    import csv
    v = [float(r[1]) for r in csv.reader(open(os.path.join(HERE, fname), encoding="utf-8")) if r and r[0][:1].isdigit()][-60:]
    if len(v) < 30: raise RuntimeError("履歴が足りない " + fname)
    return statistics.median(v)

def evaluate(start, now):
    """start = 回の開始(aware)。開始の少し前の価格で、合図の見込みと「開始時にこの値より上 / 下なら有効」の線を出す。戻り値 (文面, 知らせる数)。"""
    ny = start.astimezone(NY); jd = start.astimezone(JST).date(); hour = ny.hour
    ref_t = start - dt.timedelta(seconds=LEAD[hour]); st = start.astimezone(JST).strftime("%H:%M")
    lines = []; nsig = 0
    head = "**IG 2 時間物 %s の回(%s 終了)** %s %s 時点の見込み" % (st, (start + 2 * H1).astimezone(JST).strftime("%H:%M"), jd.strftime("%m/%d"), ref_t.astimezone(JST).strftime("%H:%M"))
    if hour == 15: head += " ※参考(紙上記録では未確認)"
    notes = []
    if bool(ny.dst()) != bool(start.astimezone(LON).dst()): notes.append("英国と米国の夏時間がずれる週: 回の時刻がずれている可能性。画面の「取引終了」を確認")
    gb = gotobi(jd)
    for pair, L, side, mfile, skip_gb in RULES[hour]:
        pip = 0.01 if pair.endswith("JPY") else 0.0001; nd = 3 if pip == 0.01 else 5
        try:
            bars = yahoo(pair, "1m", "2d")
            a, q = price_before(bars, ref_t), price_before(bars, start - L * H1, max_age=900)
            if a is None or q is None: raise RuntimeError("価格が古いか無い")
            med = threshold(mfile) if mfile else 0.0
        except Exception as e:
            lines.append("%s: 判定できず(%s)" % (pair, e)); continue
        up = side == "LOW"                                   # LOW の合図は上げ、HIGH の合図は下げ
        level = q * math.exp(med) if up else q * math.exp(-med)
        gap = (a - level) / pip * (1 if up else -1)          # 正なら今のままで合図
        word = "上" if up else "下"
        cond = "%s の IG の現在値が **%.*f より%s**なら有効" % (st, nd, level, word)
        if gap < -NEAR:
            lines.append("%s: 合図なしの見込み(今 %.*f、線 %.*f まで %.1f pip)" % (pair, nd, a, nd, level, -gap)); continue
        nsig += 1
        act = "LOW =「以上に上昇」を**売る**" if up else "HIGH =「以上に上昇」を**買う**"
        state = "合図の見込み" if gap > NEAR else "際どい(線から %+.1f pip)" % gap
        flag = " ⚠ゴトー日: 見送り候補" if (skip_gb and gb) else ""
        try: sig = hourly_stats(pair, hour, L, now)[1]; g = "\n　行使価格 − 現在値ごとの目安: " + guide(a, sig, side, pip)
        except Exception: g = ""
        lines.append("**%s: %s → %s**%s\n　%s(直前 %d 時間の起点 %.*f%s、今 %.*f)%s"
                     % (pair, state, act, flag, cond, L, nd, q, "、基準 %.1f pip" % ((math.exp(med) - 1) * q / pip) if mfile else "", nd, a, g))
    tail = "現在値に一番近い行使価格で、開始から数分以内に。価格は Yahoo の気配で IG と 1 pip ほどずれることがある。発注は手作業。"
    return "\n".join([head] + lines + ["※ " + n for n in notes] + [tail]), nsig

def send(text):
    url = (os.environ.get("IG_DISCORD_WEBHOOK") or os.environ.get("THEOPTION_DISCORD_WEBHOOK") or "").strip()
    if not url: print("送り先(IG_DISCORD_WEBHOOK)が未設定。送らない。"); return False
    if not (url.startswith("https://discord.com/api/webhooks/") or url.startswith("https://discordapp.com/api/webhooks/")):
        print("送り先が Discord のウェブフックではない。送らない。"); return False
    req = urllib.request.Request(url, data=json.dumps({"content": text[:1900]}).encode(), headers={"Content-Type": "application/json", "User-Agent": "ig-notify"})
    urllib.request.urlopen(req, timeout=30).read(); return True

def next_start(now):
    """今から 60 分以内に始まる、または 5 分以内に始まった回(NY 15:00 / 17:00、NY 月〜木)。無ければ None。"""
    ny = now.astimezone(NY)
    for h in (15, 17):
        s = dt.datetime(ny.year, ny.month, ny.day, h, tzinfo=NY)
        if s.weekday() < 4 and -300 <= (s - now).total_seconds() <= 3600: return s
    return None

def main():
    args = sys.argv[1:]; dry = "--dry-run" in args; always = "--always" in args
    only = args[args.index("--round") + 1].split(",") if "--round" in args else None   # 07 / 05 / 07,05
    if "--at" in args:
        now = dt.datetime.fromisoformat(args[args.index("--at") + 1].replace("Z", "+00:00")); start = next_start(now)
    else:
        now = dt.datetime.now(UTC); start = next_start(now)
        if start is not None:
            wait = (start - dt.timedelta(seconds=LEAD[start.astimezone(NY).hour] - 20) - now).total_seconds()
            if wait > 0: print("判定の時刻まで %d 秒待つ" % wait, flush=True); time.sleep(wait)
            now = dt.datetime.now(UTC)
    if start is None: print("今は回の開始の前後ではない。何もしない。"); return
    if only and {17: "07", 15: "05"}[start.astimezone(NY).hour] not in only: print("対象外の回。何もしない。"); return
    text, nsig = evaluate(start, now)
    print(text)
    if dry: return
    if text.count("判定できず") >= 3: print("送信:", send(text + "\n⚠ 価格を取れず判定できませんでした。IG の画面で確認してください。")); return
    if nsig or always: print("送信:", send(text))
    else: print("合図なし。送らない。")

if __name__ == "__main__":
    main()
