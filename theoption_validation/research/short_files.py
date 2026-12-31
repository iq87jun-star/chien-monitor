"""短期の商品の記録(お試し口座の to_short.py が残す表)を読む共通の部品と、「数えるのは 1 回だけ」を守る部品。short_day.py・q253_judge.py・q256_judge.py・q257_judge.py が使う。

読み方: 列の名前は決まっているもの(HEAD)を使う。電源が落ちて見出しが消えたり欠けたりしていても、その後の行は読む。列の数が合わない行、最初の列が日付や番号でない行、判定の時刻が途中で切れている行は使わず、数を BAD に残す。
"""
import collections, contextlib, datetime as dt, glob, hashlib, io, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); UTC = dt.timezone.utc; JST = dt.timezone(dt.timedelta(hours=9))
HEAD = {k: v.split(",") for k, v in {
    "short_quotes_demo": "day,window,t_jst,contract,n,rate_med,dist_med,dist_min,dist_max,half_med,hl_med,payout,status",
    "short_ticks_demo": "recv_utc,asset,rate,rate_at,n",
    "short_fast_demo": "recv_utc,contract,rate,rate_at,strike",
    "short_payouts_demo": "day,window,t_jst,asset,dur,type,payout_high,payout_low,status,open_time,cutoff_time",
    "short_min_demo": "minute_utc,asset,r0,r2,r5,r10,r30,age0_ms,n,clock_off_s",
    "short_trades_demo": "day,window,pair,dur,try,send_jst,clock_off_s,resp_ms,http,codes,ok,trade_id,seen_rate,seen_at,payout_seen,strike,trading_time,close_time,note",
    "short_results_demo": "trade_action_id,contract,amount,payout_multiplier,strike,expiration_strike,income,status,state,start_time,expiration_time",
    "live_trades_demo": "trade_action_id,contract,asset,selection,amount,payout_multiplier,strike,expiration_strike,income,status,state,start_time,expiration_time"}.items()}
MADE = "作り物.txt"   # 作り物の記録の置き場の印。--try は、これがある置き場でしか動かない
BAD = collections.OrderedDict()   # ファイル名 → (使えない行の数, 見出しが無いか)
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def when(s):
    try: t = dt.datetime.fromisoformat(str(s).strip().replace("Z", "+00:00")); return t if t.tzinfo else t.replace(tzinfo=UTC)
    except ValueError: return None
def read(path):
    """そろっている行だけの一覧(辞書)。ファイルが無ければ空"""
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f: t = f.read()
    except OSError: return []
    name = os.path.basename(path); bad = len(re.findall("\0+", t)); L = [x for x in t.replace("\0", "\n").splitlines() if x.strip()]   # NUL の塊(電源が落ちた跡)は行の切れ目と見る。前後の行がくっついて、別の値に見えないように
    full = next((h for k, h in HEAD.items() if name.startswith(k)), None); first = L[0].split(",") if L else []; F = ",".join(full or [])
    own = bool(L) and (full is None or L[0] == F or first[0] == full[0] and set(full) <= set(first)); h = first if own else full or []; ids = h[:1] == ["trade_action_id"]; out = []   # own = そのファイルの見出しを使う(欠けた・こわれた見出しは使わない)
    for x in L[1:] if own else L:
        z = x.split(",")
        if z == h: continue
        if len(z) == len(h) and (full is None and not ids or re.match(r"\d+$" if ids else r"20\d\d-\d\d-\d\d", z[0])) and (h[-1] != "expiration_time" or len(z[-1]) >= 19): out.append(dict(zip(h, z)))
        else: bad += 1
    BAD[name] = (bad, bool(L) and not own); return out
def both(root, name):
    """本来の名前と、書けなかった時に残す「_b」の両方"""
    return [r for q in ("", "_b") for r in read(os.path.join(root, name + q + ".csv"))]
def skipped():
    """読めなかった行のまとめ(無ければ空)"""
    return " / ".join(f"{k} {n} 行" + ("・見出しなし" if h else "") for k, (n, h) in BAD.items() if n or h)
class Tee:
    def __init__(s, *a): s.a = a
    def write(s, x): [f.write(x) for f in s.a]; return len(x)
    def flush(s): [f.flush() for f in s.a]
@contextlib.contextmanager
def once(name, first, files, trial=False, folder=None, made=()):
    """決めた日(first)より前と、もう数えた後は、止める。値を出す直前に、受け取った関数を呼ぶ。その時に、数え始めた印と使うファイルの指紋を once/<name>_止まったN.txt に書き(途中で PC やプログラムが止められても、値を見た跡が残る)、最後まで出たら、画面に出したものを足して once/<name>.txt に直す。
    trial = 作り物での試し。どちらの決まりも見ず、何も残さない。本物の記録の結果を跡なしで見てしまわないように、made の置き場の全部に印(MADE)が無ければ動かない"""
    if trial:
        if not made or not all(os.path.exists(os.path.join(x, MADE)) for x in made): sys.exit(f"--try は、「{MADE}」を置いた作り物の置き場でだけ使える(本物の記録では使えない)")
        print("(試し。決めた日と回数の決まりは見ず、何も残さない)"); yield lambda: None; return
    p = os.path.join(folder or os.path.join(HERE, "once"), name + ".txt"); t = dt.datetime.now(JST)
    if t.date() < first: sys.exit(f"まだ数えない: {first} から")
    if os.path.exists(p): sys.exit(f"もう数えてある(1 回だけと決めてある): {os.path.basename(p)}")
    buf = io.StringIO(); began = []; end = ""
    def start():
        if began: return
        z = [f"  {os.path.basename(f)} {hashlib.sha256(open(f, 'rb').read()).hexdigest()[:16]}" for f in files() if os.path.isfile(f)]; w = f"使ったファイル {len(z)} 個\n" + "\n".join(z) + "\n"; os.makedirs(os.path.dirname(p), exist_ok=True)
        q = next(x for x in (f"{p[:-4]}_止まった{i}.txt" for i in range(1, 1000)) if not os.path.exists(x))   # 途中で止まった回は別の名前で残し、直してから数え直せるようにする
        with open(q, "x", encoding="utf-8") as f: f.write(f"{t:%Y-%m-%d %H:%M} JST に数え始めた(この下に結果が無ければ、途中で止められた)\n{w}")
        began.extend((q, w))
    try:
        with contextlib.redirect_stdout(Tee(sys.stdout, buf)): yield start
    except BaseException as e: end = f"\n途中で止まった: {e!r}"; raise
    finally:
        if began:
            q, w = began
            with open(q, "w", encoding="utf-8") as f: f.write(f"{t:%Y-%m-%d %H:%M} JST に数えた\n{buf.getvalue()}{end}\n{w}")
            if not end: os.rename(q, p); q = p
            print("結果を残した:", os.path.basename(q), "(すぐにコミットして送る。無くなると、2 回目が動いてしまう)")
