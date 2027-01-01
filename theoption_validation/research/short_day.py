"""短期の商品の実測(お試し口座、to_short.py)が、その日ちゃんと取れているかを見る。毎朝の確認用。

使い方: python3 -B short_day.py <記録の standby フォルダー> <日付 YYYY-MM-DD>
出すもの: 動くはずの窓と終わりの番号、値の行数、通信の失敗、買わなかった理由、時計の差、倍率(素の上下の真ん中の値)、注文の本数・断られた番号・返事なし、履歴にまだ無い取引の数。
  「気になる所」には、次のものも出す: 起動しなかった・遅れて起動した・途中で終わった窓(PC が止まっていた日や、再起動の後にサインインしていない日に気づくため)、値や倍率の記録が無い窓、決まりの本数に届かなかった日、
  前後の値がそろわない取引の数、注文の表に無いのに履歴にある短期の取引の数、途中で切れた行、値が途切れている窓(10 秒ごとの行が 8 割に届かない)。
  入れた日は、入れる前の時刻の窓も「記録が無い」と出る。業者の休みの日は、終わりの番号 4 で正しい。土日の窓は翌朝 4:50 に終わるので、その後に見る。
出さないもの: 勝ち負け、建値のずれ。台帳 Q253・Q256・Q257 で「数えるのは 1 回だけ」と決めてあるので、途中では見ない。
"""
import collections, datetime as dt, glob, json, os, statistics as st, sys
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import short_files as F, q257_judge as J
from short_files import num
CODE = {"0": "読めた", "2": "鍵が無い", "3": "お試しの鍵でない", "4": "つながったが値が無い", "5": "つながらない", "6": "自宅の PC でない", "7": "期間が終わった", "8": "値が 1 つも読めない", "9": "Python が動かなかった", "10": "機械の役割が読めない"}
D = dt.date; END = {"ldn": D(2027, 2, 27), "fix": D(2027, 2, 26), "noon": D(2027, 2, 26), "crypto": D(2027, 1, 31), "wk": D(2027, 3, 28)}   # to_short.py の LAST(wk は始まりの日)
FIX = {D(2027, 1, 8), D(2027, 1, 15), D(2027, 1, 29), D(2027, 2, 5), D(2027, 2, 19), D(2027, 2, 25), D(2027, 2, 26)}; READ = {D(2027, 1, 5), D(2027, 1, 20), D(2027, 1, 25), D(2027, 2, 10), D(2027, 2, 15)}; COIN0 = D(2027, 1, 6)   # 仲値で 6 本買う日 / 読むだけのゴトー日(買い始める前の 1/5 と、月曜・水曜)/ 暗号資産を 2 本買い始める日
SPAN = {"ldn": ("00:57", "01:08:00"), "fix": ("09:45", "09:59:30"), "noon": ("12:20", "12:24:00"), "crypto": ("20:00", "20:15:00"), "wk": ("08:00", "04:50:00")}   # 窓の始まりと終わり(ldn は 2 月まで。wk の終わりは翌朝)
LONG = {"ldn": 660, "fix": 870, "noon": 240, "crypto": 900}   # 窓の長さ(秒)
COIN = ("XBTUSD", "ETHUSD"); PAY = {"fix": [(p, d) for p in J.YEN for d in ("1M", "3M")], "crypto": [(p, "5M") for p in COIN], "wk": [(p, "5M") for p in COIN]}   # 倍率の一覧に要る商品
IDLE = ("時間を過ぎている", "始まりまで 30 分より長い", "曜日が違う")   # 終わりの番号は 0 でも、何も残していない回の言葉
def planned(d):
    """その日(日本時間)に動くはずの窓"""
    w = d.weekday(); return [k for k, on in (("ldn", 1 <= w <= 5), ("fix", w < 5), ("noon", w < 5), ("crypto", True), ("wk", w >= 5)) if on and d <= END[k]]
def main(root, day):
    ymd = day.replace("-", ""); bad = []; d0 = D.fromisoformat(day); jday = lambda s: (lambda t: str(t.astimezone(F.JST).date()) if t else "")(F.when(s))
    try: R = [r for r in (x.split(",") for x in open(os.path.join(root, "short_runs.csv"), encoding="utf-8-sig", errors="replace").read().replace("\0", "\n").splitlines()) if len(r) >= 5 and r[0].startswith(day)]   # 見出しなし: 始まり、終わり、窓、版、番号、最後の言葉
    except OSError: R = []
    idle = lambda r: r[4] == "0" and next((x for x in IDLE if x in " ".join(r[5:])), None)
    print("起動", len(R), "回: " + " / ".join(f"{r[0][11:16]} {r[2]} {idle(r) or CODE.get(r[4], r[4])}(v{r[3]})" for r in R if idle(r) != "曜日が違う"))
    for k in planned(d0):
        x = [r for r in R if r[2] == k]; y = [r for r in x if r[4] == "0" and not idle(r)]
        if not x: bad.append(f"{k}: 起動していない(PC が止まっていた・サインインしていない・記録が送られていない、のどれか)")
        elif all(idle(r) for r in x): bad.append(f"{k}: 記録が無い({idle(x[-1])})")
        if not y: continue
        a, b = SPAN[k]; b = f"{d0 + dt.timedelta(days=k == 'wk')}T{b}"; s, e = min(r[0] for r in y), max(r[1] for r in y)
        if s[11:16] > a: bad.append(f"{k}: 遅れて始まった({s[11:16]}、決まりは {a})")
        if e < b: bad.append(f"{k}: 途中で終わった({e[11:16]}、決まりは {b[11:16]})")
        have = {(r["asset"], r["dur"]) for r in F.both(root, f"short_payouts_demo_{ymd}_{k}") if r["type"] == "HIGHLOW" and num(r["payout_low"])}; gone = [" ".join(z) for z in PAY.get(k, []) if z not in have]
        if gone: bad.append(f"{k}: 倍率の記録が無い({'・'.join(gone)})")
        if k == "wk": continue
        q = collections.defaultdict(set); [q[r["contract"].split("|")[0]].add(r["t_jst"]) for r in F.both(root, f"short_quotes_demo_{ymd}_{k}")]; gone = [p for p in (COIN if k == "crypto" else J.YEN) if not q[p]]   # 10 秒ごとの行がある時刻
        if gone: bad.append(f"{k}: 値の記録が無い({'・'.join(gone)})")
        thin = [f"{p} {1000 * len(q[p]) // LONG[k]}%" for p in (COIN if k == "crypto" else J.YEN) if q[p] and 10 * len(q[p]) < .8 * LONG[k]]
        if thin: bad.append(f"{k}: 値が途切れている(10 秒ごとの行がある割合 {'・'.join(thin)})")
    bad += [f"{r[2]} の終わりの番号 {r[4]}({CODE.get(r[4], '?')})" for r in R if r[4] not in ("0", "7")]   # 4 は業者の休みの日なら正しい
    for p in sorted(glob.glob(os.path.join(root, f"short_*_demo_{ymd}*.csv"))): print("  ", os.path.basename(p), len(F.read(p)), "行")
    if d0 in FIX | READ and "fix" in {r[2] for r in R if r[4] == "0"}:   # ゴトー日の 9:55:00〜20 に届いた、USDJPY のスプレッド型の線(Q253 の材料)。数だけ
        t0 = dt.datetime(d0.year, d0.month, d0.day, 0, 55, tzinfo=F.UTC); n = collections.Counter(tuple(r["contract"].split("|")[2:5:2]) for r in F.both(root, f"short_fast_demo_{ymd}_fix") if r["contract"].startswith("USDJPY|FD|") and "|SPREAD|" in r["contract"] and num(r["strike"]) and 0 <= ((F.when(r["recv_utc"]) or t0 - dt.timedelta(1)) - t0).total_seconds() < 20)
        print("   ゴトー日の線(9:55:00〜20、USDJPY)", " ".join(f"{d}{'上' if s == 'HIGH' else '下'} {n[(d, s)]}" for d in ("3M", "5M") for s in ("HIGH", "LOW"))); gone = [f"{d}{s}" for d in ("3M", "5M") for s in ("HIGH", "LOW") if n[(d, s)] < 5]
        if gone: bad.append(f"fix: スプレッド型の線が 5 件に届かない({'・'.join(gone)})")
    if "wk" in planned(d0):
        n = collections.Counter(r["asset"] for r in F.both(root, f"short_min_demo_{ymd}") if r["r2"]); print("   土日の分ごとの記録", " ".join(f"{p} {n[p]} 行" for p in COIN), "(ずっと動いていれば 1,250 行ずつほど)")
        if min(n[p] for p in COIN) < 1000: bad.append("wk: 分ごとの記録が少ない(" + " ".join(f"{p} {n[p]}" for p in COIN) + "。1,250 行ずつほどあるはず)")
    K = collections.Counter(); why = []
    try: lines = open(os.path.join(root, f"short_demo_{ymd}.jsonl"), encoding="utf-8", errors="replace").read().splitlines()
    except OSError: lines = []; R and bad.append("その日の記録(jsonl)が無い(通信の失敗と、買わなかった理由が分からない)")
    for l in lines:
        try: r = json.loads(l); K[r.get("kind")] += 1
        except (ValueError, AttributeError, TypeError): K["読めない行"] += 1; continue
        if r.get("kind") == "skip": f = r.get("frame"); why.append("9:55 の AUDJPY の脚が済まない" if f == "nkd" else "脚の表が読めない" if f == "legs" else f"時計の差 {f.get('clock')} 秒" if isinstance(f, dict) else f"上の脚がある {f}")
    print("   記録の種類", dict(K)); bad += [f"買わなかった: {w}" for w in why] + ([f"通信の失敗 {K['error']} 回"] if K["error"] else []) + ([f"読めない形の値がある({K['odd']} 件まで記録)"] if K["odd"] else []) + ([f"履歴を取れなかった回がある({K['history_http']})"] if K["history_http"] else [])
    P = collections.defaultdict(list)
    for p in glob.glob(os.path.join(root, f"short_payouts_demo_{ymd}_*.csv")):
        for r in F.read(p):
            v = [x for x in (num(r["payout_high"]), num(r["payout_low"])) if x is not None]
            if r["type"] == "HIGHLOW" and v: P[(r["asset"], r["dur"])].append(min(v))
    for a in sorted({k[0] for k in P}): print("  倍率(素の上下、低いほう)", a, " ".join(f"{d}={st.median(P[(a, d)])}" for d in ("15S", "30S", "1M", "3M", "5M") if (a, d) in P))
    T = [r for r in F.both(root, "short_trades_demo") if r["day"] == day]; Z = F.both(root, "short_results_demo"); H = {r["trade_action_id"] for r in Z}
    for w, need in [("fix", 6 if d0 in FIX else 0), ("crypto", 2 if COIN0 <= d0 <= END["crypto"] else 0)]:
        x = [r for r in T if r["window"] == w]; ok = [r for r in x if r["ok"] == "1"]; miss = [r for r in ok if r["trade_id"] not in H]; c = collections.Counter(r["codes"] or r["note"] for r in x if r["ok"] != "1"); quiet = [r for r in x if "返事なし" in r["note"]]
        if x: print(f"  注文 {w}: 送った {sum(1 for r in x if r['send_jst'])} 回・買えた {len(ok)} 本(決まりは {need} 本)・買えなかった分 {dict(c)}・履歴にまだ無い {len(miss)}・時計の差 {sorted({r['clock_off_s'] for r in x})}")
        elif need: print(f"  注文 {w}: なし(決まりは {need} 本)")
        dup = [k for k, n in collections.Counter((r["pair"], r["dur"]) for r in ok).items() if n > 1]; bad += ([f"{w}: 同じ商品を 2 本買った {dup}"] if dup else []) + ([f"{w}: 返事なし {len(quiet)}"] if quiet else []) + ([f"{w}: 履歴に無い {len(miss)} 本"] if miss else [])
        if len(ok) < need: bad.append(f"{w}: 買えたのは {len(ok)} 本(決まりは {need} 本)")
        if len(ok) > need: bad.append(f"{w}: 買えた本数が決まりより多い {len(ok)}")
    for kind, w in (("fx", "fix"), ("coin", "crypto")):   # 本数だけ。値は出さない
        x = [t for t in J.load(root, kind) if t["day"] == day and t["done"]]; n = sum(None in (t["r0"], t["r1"]) for t in x)
        if n: bad.append(f"{w}: 前後の値がそろわない取引 {n} 本(ずれを数えられない)")
    mid = {r["trade_id"] for r in F.both(root, "mid_trades_demo") if r.get("ok") == "1"} | {r.get("trade_action_id") for r in F.both(root, "mid_results_demo")}   # 候補 4〜6 の実測(to_mid.py)が買った 5 分の商品は、知っている取引。そちらの確かめは q306_demo_mid.py day
    mine = mid | {r["trade_id"] for r in F.both(root, "short_trades_demo") if r["ok"] == "1"}; quiet = sum("返事なし" in r["note"] for r in T); extra = {r["trade_action_id"] for r in Z + F.both(root, "live_trades_demo") if "|FD|" in r["contract"] and jday(r["start_time"]) == day} - mine
    if len(extra) > quiet: bad.append(f"注文の表に無い短期の取引が、履歴に {len(extra) - quiet} 本ある")
    cut = [f"{k} {n} 行" + ("(見出しなし)" if h else "") for k, (n, h) in F.BAD.items() if ymd in k and (n or h)]; old = sum(n for k, (n, h) in F.BAD.items() if ymd not in k)
    if cut: bad.append("途中で切れていて使えない行: " + "、".join(cut))
    if old: print(f"   積み重ねの表(注文・履歴)の使えない行 {old} 行(前の日の分も入る)")
    print("気になる所:", " / ".join(bad) if bad else "なし")
if __name__ == "__main__": main(*sys.argv[1:3])
