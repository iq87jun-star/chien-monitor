"""Q306: お試し口座で 1 日 1 本ずつ買う H・A・G(to_mid.py)の記録を読む。登録文面(ideas.csv の Q306)どおり。勝率は数えない(勝率は Q303 = q303_forward.py が公開の値で数える)。
使い方:
  q306_demo_mid.py day <standby> <日付 YYYY-MM-DD(日本)> [次の日付 …]   毎朝の確かめ: 動くはずの窓が動いたか、注文と記録に気になる所が無いか(まだ終わっていない窓は見ない。朝は、前の日と今日の 2 つを渡す)
  q306_demo_mid.py sum <standby>                                        脚ごとの、ここまでの日数と (a)(b)(c)(途中で見てよい数だけ)
  q306_demo_mid.py judge <H|A|G> <standby> <FXCM の置き場,…> <Deriv の足の置き場,…(無ければ -)> [--go] [--final] [--try]   決めた日数がそろった後に 1 回だけ。--go が無ければ、材料がそろっているかを言うだけ。--final = 足りない値や履歴が、もうそろわないと確かめた時だけ
登録の文の読み方で、決めておいたことは README 追補451(最初の記録より前に書いた)。
材料: mid_runs.csv(起動)、mid_trades_demo.csv(注文と、買わなかった理由)、mid_results_demo.csv(履歴。そこに無い取引は、to_live.py が同じ口座の履歴を写した live_trades_demo.csv から拾う。番号が分かっていれば番号で、返事が無かった注文は銘柄・向き・時刻で)、mid_ticks_demo_*(1 秒ごとの業者の値)、FXCM の 1 分足"""
import collections, datetime as dt, glob, json, os, statistics as st, sys
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import short_files as F
from zoneinfo import ZoneInfo
from short_files import num
D, ONE, JST, UTC = dt.date, dt.timedelta(1), F.JST, F.UTC; NY, LDN = ZoneInfo("America/New_York"), ZoneInfo("Europe/London")
F.HEAD.update({k: v.split(",") for k, v in {
    "mid_ticks_demo": "recv_utc,asset,rate,rate_at,n", "mid_fast_demo": "recv_utc,contract,rate,rate_at,strike", "mid_change_demo": "recv_utc,contract,expiration,payout,status,open,cutoff",
    "mid_list_demo": "day,window,t_jst,asset,family,dur,type,expiration,payout_high,payout_low,status,open,cutoff",
    "mid_trades_demo": "day,local_day,leg,contract,judge_utc,try,send_jst,clock_off_s,resp_ms,http,codes,ok,trade_id,seen_rate,seen_at,payout_seen,status_seen,cutoff_seen,strike,payout_answer,trading_time,close_time,cond,note",
    "mid_results_demo": F.HEAD["short_results_demo"] and ",".join(F.HEAD["short_results_demo"])}.items()})
CODE = {"0": "読めた", "2": "鍵が無い", "3": "お試しの鍵でない", "4": "つながったが値が無い", "5": "つながらない", "6": "自宅の PC でない", "7": "期間が終わった", "8": "値が 1 つも読めない", "9": "Python が動かなかった", "10": "機械の役割が読めない", "11": "to_short.py が読めない", "13": "商品の一覧が途中までしか届かなかった"}
LEG = {"H": dict(p="USDCAD", z=NY, win="nyn", at=(11, 55), judge=(12, 0), up=False, need=20, least=12, bad=2, flip=3, wd=(0, 1, 2, 3, 4)),
       "A": dict(p="EURUSD", z=LDN, win="l13", at=(12, 50), judge=(13, 0), up=False, need=12, least=8, bad=1, flip=2, wd=(4,)),
       "G": dict(p="EURUSD", z=LDN, win="l13", at=(12, 59), judge=(13, 4), up=True, need=20, least=12, bad=2, flip=3, wd=(0, 1, 2, 3))}
SPAN = {"nyn": (NY, (11, 44), (12, 5)), "l13": (LDN, (12, 44), (13, 11)), "list": (JST, None, None)}; BUY = (D(2027, 1, 12), D(2027, 5, 31)); LIST_END = D(2027, 2, 27); PAY = 1.90
SHOP = ("倍率が", "判定の時刻が合う商品が無い", "商品が無い", "受付が", "締め切りの後")      # 業者の側の理由で買えなかった = (a) の ×
went = lambda r: bool(r["send_jst"]) and not r["note"].startswith("送れなかった")   # 業者に届いた注文。線が切れていて出ていかなかった注文は、送った注文に数えない
at = lambda d, z, h, m: dt.datetime(d.year, d.month, d.day, h, m, tzinfo=z)
def last_weekday(d):
    x = D(d.year + d.month // 12, d.month % 12 + 1, 1) - ONE
    while x.weekday() > 4: x -= ONE
    return x
def planned(leg, d):
    """その日(現地)に買う予定がある脚か。G は、条件に合う日かどうかは記録を見るまで分からない"""
    return BUY[0] <= d <= BUY[1] and d.weekday() in LEG[leg]["wd"] and not (leg == "H" and d == last_weekday(d))
def table(root):
    """脚 → {現地の日付: その日の答え}。答え = (種類, 買えた取引の番号の一覧, 行の一覧)。種類: 買えた / 倍率・商品 / 断られた / 返事なし / 条件 / こちら"""
    g = collections.defaultdict(list); o = {k: {} for k in LEG}
    for r in F.both(root, "mid_trades_demo"):
        if r["leg"] in LEG: g[(r["leg"], r["local_day"])].append(r)
    for (leg, d), x in g.items():
        ok = list(dict.fromkeys(r["trade_id"] for r in x if r["ok"] == "1")); sent = [r for r in x if went(r)]
        k = "買えた" if ok else "返事なし" if any("返事なし" in r["note"] for r in x) else "倍率・商品" if any(r["note"].startswith(SHOP) for r in x) else "断られた" if sent else "条件" if any(r["note"].startswith("条件に合わない") for r in x) else "こちら"
        o[leg][D.fromisoformat(d)] = (k, ok, x)
    return o
def history(root):
    """取引の番号 → 履歴の行。この実測が書いた結果の表に無い取引は、to_live.py の写し(終わった取引だけ)から拾う"""
    H = {r["trade_action_id"]: r for r in F.both(root, "mid_results_demo")}; C = {r["trade_action_id"]: r for r in F.both(root, "live_trades_demo") if str(r["status"]).lower() == "closed"}; T = table(root)
    more = [C.get(i) for g in T.values() for x in g.values() for i in x[1]] + [found(k, d, x, C) for k in T for d, x in T[k].items() if x[0] == "返事なし" and not found(k, d, x, H)]; return {**{r["trade_action_id"]: r for r in more if r}, **H}
def found(leg, d, x, H):
    """その日に買えた取引の、履歴の行(2 本買えた日は、最初の 1 本)。返事が無かった注文は、同じ銘柄・同じ向きで、狙った時刻の 10 秒前から 4 分後までに始まった取引(2 つあれば、早いほう)を当てる"""
    L = LEG[leg]
    if x[0] != "返事なし": return H.get(x[1][0]) if x[1] else None
    a = at(d, L["z"], *L["at"]); return min((r for r in H.values() if r["contract"].startswith(L["p"] + "|") and r["contract"].endswith("HIGH" if L["up"] else "LOW") and F.when(r["start_time"]) and -10 <= (F.when(r["start_time"]) - a).total_seconds() <= 240), key=lambda r: F.when(r["start_time"]), default=None)
def counted(leg, T): return sorted(d for d, x in T[leg].items() if x[0] in ("買えた", "倍率・商品", "断られた", "返事なし"))
def parts(leg, days, T, H):
    """(a)(b)(c) の数。days = 数える日"""
    L = LEG[leg]; X = {d: T[leg][d] for d in days}; shop = [d for d in days if X[d][0] == "倍率・商品"]; hit = {d: found(leg, d, X[d], H) for d in days}; got = [d for d in days if X[d][0] == "買えた" or hit[d]]; sent = [d for d in days if d not in shop or any(went(r) for r in X[d][2])]
    deal = {d: [H.get(i) for i in X[d][1]] or [hit[d]] for d in got}; pay = [num(h["payout_multiplier"]) if h else None for d in got for h in deal[d]]   # (b) は買えた全部の取引。読めない・履歴に無いものは None
    lag = [(t - at(d, L["z"], *L["at"])).total_seconds() for d in got for t in [F.when(hit[d]["start_time"]) if hit[d] else None] if t]   # 約定の時刻は履歴の値だけ
    return dict(n=len(days), shop=shop, sent=sent, got=got, hit=hit, pay=pay, low=[x for x in pay if x is not None and x < PAY - 5e-4], lag=lag, codes=collections.Counter(c for d in days for r in X[d][2] for c in r["codes"].split("/") if c))
def lines(leg, P):
    """(a)(b)(c) の答え。○・×・? = 確かめられず"""
    L = LEG[leg]; a = "○" if len(P["shop"]) <= L["bad"] else "×"; b = "×" if P["low"] else "○" if P["pay"] and None not in P["pay"] else "?"
    c = "?" if not P["sent"] else "×" if 10 * len(P["got"]) < 8 * len(P["sent"]) else "?" if not P["lag"] else "○" if st.median(P["lag"]) <= 3 else "×"; return a, b, c
def show(leg, P):
    a, b, c = lines(leg, P); print(f"  (a) 商品と倍率 {a}: 1.90 倍以上で買える商品が無かった日 {len(P['shop'])} / {P['n']}(線 {LEG[leg]['bad']} 日まで)"); print(f"  (b) 確定の倍率 {b}: 履歴で見えた {sum(x is not None for x in P['pay'])} / {len(P['pay'])} 本、1.90 倍より低い {len(P['low'])} 本 {dict(collections.Counter(P['pay']))}")
    print(f"  (c) 買えたか {c}: 注文を送った {len(P['sent'])} 日のうち {len(P['got'])} 日、狙った秒から約定まで " + (f"真ん中 {st.median(P['lag']):.1f} 秒・一番遅い {max(P['lag']):.1f} 秒" if P["lag"] else "なし") + (f"、断りの番号 {dict(P['codes'])}" if P["codes"] else "")); return a, b, c
def summary(root):
    T, H = table(root), history(root)
    for leg, L in LEG.items():
        days = counted(leg, T); k = collections.Counter(x[0] for x in T[leg].values()); print(f"{leg}({L['p']} の{'上' if L['up'] else '下'}): 数える日 {len(days)} / {L['need']}。内わけ {dict(k)}" + ("(下の数は、古いほうから決めた日数だけ)" if len(days) > L["need"] else "")); days and show(leg, parts(leg, days[:L["need"]], T, H))
    print("(d) と勝ち負けは、決めた日数がそろうまで見ない"); F.skipped() and print("使えない行:", F.skipped())
def right_end(leg, d, h):
    """履歴の判定の時刻が、決めた商品のものか(H・A は決めた時刻、G は約定から 5 分)"""
    a, b = F.when(h["start_time"]), F.when(h["expiration_time"]); L = LEG[leg]; return bool(a and b) and abs((b - (a + dt.timedelta(minutes=5) if leg == "G" else at(d, L["z"], *L["judge"]))).total_seconds()) <= 2
def day(root, s, now=None):
    """毎朝の確かめ。勝ち負けと値のずれは出さない"""
    now = now or dt.datetime.now(JST)
    d0 = D.fromisoformat(s); bad = []; T, H = table(root), history(root); ymd = s.replace("-", "")
    R = [r for n in ("mid_runs.csv", "mid_runs_b.csv") if os.path.isfile(os.path.join(root, n)) for r in (x.split(",") for x in open(os.path.join(root, n), encoding="utf-8-sig", errors="replace").read().replace("\0", "\n").splitlines()) if len(r) >= 5 and "2027" <= r[0][:4] <= "2030"]   # _b = 表に書けなかった時の控え
    W = []
    for win in ("list", "nyn", "l13"):
        for d in (d0 - ONE, d0):   # d = 現地の日付
            z, a, b = SPAN[win]; w = [(at(d, JST, h, 0) + dt.timedelta(seconds=20), at(d, JST, h, 2) + dt.timedelta(seconds=10)) for h in (0, 1)] if win == "list" else [(at(d, z, *a), at(d, z, *b))]
            for t0, t1 in w:
                if t0.astimezone(JST).date() == d0 and d.weekday() in ((1, 2, 3, 4, 5) if win == "list" else range(5)) and d <= (LIST_END if win == "list" else BUY[1]): W.append((win, d, t0, t1))
    for win, d, t0, t1 in sorted((w for w in W if w[3] + dt.timedelta(minutes=2) < now), key=lambda x: x[2]):   # まだ終わっていない窓は見ない
        L0 = lambda t: t.astimezone(JST).replace(tzinfo=None); mine = [r for r in R if r[2] == win and dt.datetime.fromisoformat(r[0]) <= L0(t1) and dt.datetime.fromisoformat(r[1]) >= L0(t0)]; name = f"{win} {L0(t0):%H:%M}"
        if not mine: bad.append(f"{name}: 起動していない(PC が止まっていた・サインインしていない・記録が送られていない、のどれか)"); bad += [f"{k}: 起動の行は無いが、注文の表には行がある({T[k][d][0]}、送った {sum(map(went, T[k][d][2]))} 回)= 動いた後に止まった" for k in LEG if LEG[k]["win"] == win and d in T[k]]; continue
        bad += [f"{name}: {x[0][11:19]} に起動した回が、番号 {x[4]}({CODE.get(x[4], '?')})" for x in mine if x[4] != "0"]; r = max(mine, key=lambda r: (r[4] == "0", r[1])); print(f"  {name} 起動 {min(x[0] for x in mine)[11:19]} 終わり {r[1][11:19]} v{r[3]} 番号 {r[4]}({CODE.get(r[4], '?')}) {' '.join(r[5:])[:160]}")
        fine = r[4] == "0"   # うまく終わった回が無い窓は、下の起動・一覧・値の確かめを飛ばし(番号で分かる)、注文の行だけを見る
        if fine and dt.datetime.fromisoformat(r[1]) < L0(t1) - dt.timedelta(seconds=2): bad.append(f"{name}: 途中で終わった({r[1][11:19]}、決まりは {L0(t1):%H:%M:%S})")
        if win == "list" and not fine: continue
        if win == "list": n = len([x for x in F.both(root, f"mid_list_demo_{ymd}") if x["window"] == "list" and x["t_jst"][:2] == f"{L0(t0):%H}"]); print(f"    商品の一覧 {n} 行"); n < 100 and bad.append(f"{name}: 商品の一覧が {n} 行しかない"); continue
        p = "USDCAD" if win == "nyn" else "EURUSD"; got = {x["recv_utc"][:19] for x in F.both(root, f"mid_ticks_demo_{ymd}_{win}") if x["asset"] == p}; full = (t1 - t0).total_seconds(); late = [x for x in mine if dt.datetime.fromisoformat(x[0]) > L0(t0)]; print(f"    {p} の値がある秒 {len(got)} / {full:.0f}")
        if fine and 10 * len(got) < 5 * full: bad.append(f"{name}: 値が届いた秒が少ない({len(got)} / {full:.0f})")
        if fine and late and len(late) == len(mine): bad.append(f"{name}: 遅れて始まった({min(x[0] for x in late)[11:19]})")
        for leg in [k for k in LEG if LEG[k]["win"] == win and planned(k, d)]:
            x = T[leg].get(d)
            if not x: bad += [f"{leg}: 注文の表に行が無い({d})"] * fine; continue
            sent = [r for r in x[2] if r["send_jst"]]; h = found(leg, d, x, H); print(f"    {leg} {d}: {x[0]}・送った {len(sent)} 回・買えた {len(x[1])} 本・番号 {dict(collections.Counter(r['codes'] for r in sent if r['codes']))}・時計の差 {x[2][-1]['clock_off_s']} 秒・条件 {x[2][-1]['cond'] or '-'}・理由 {x[2][-1]['note'] or '-'}・確定の倍率 {h['payout_multiplier'] if h else '-'}")
            if x[0] in ("倍率・商品", "断られた", "返事なし", "こちら"): bad.append(f"{leg}: {x[0]}({x[2][-1]['note'] or x[2][-1]['codes']})")
            if len(x[1]) > 1: bad.append(f"{leg}: 同じ日に {len(x[1])} 本買った")
            if x[1] and not h: bad.append(f"{leg}: 買えた取引が履歴の表に無い")
            if h and (num(h["payout_multiplier"]) or 0) < PAY - 5e-4: bad.append(f"{leg}: 確定の倍率が {h['payout_multiplier'] or '空'}")
            lag = (F.when(h["start_time"]) - at(d, LEG[leg]["z"], *LEG[leg]["at"])).total_seconds() if h and F.when(h["start_time"]) else 0
            if lag > 10: bad.append(f"{leg}: 約定が遅い(狙った時刻の {lag:.0f} 秒後)")
            if lag < -1: bad.append(f"{leg}: 約定が早すぎる(狙った時刻の {-lag:.0f} 秒前)")
            if h and not right_end(leg, d, h): bad.append(f"{leg}: 判定の時刻が決まりと違う({h['expiration_time']})")
    K = collections.Counter()
    for l in (open(f, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(f := os.path.join(root, f"mid_demo_{ymd}.jsonl")) else []):
        try: x = json.loads(l); K["買う所の失敗" if x.get("kind") == "error" and str(x.get("frame")).startswith("buy ") else x.get("kind")] += 1
        except (ValueError, AttributeError, TypeError): K["読めない行"] += 1
    print("  記録の種類", dict(K)); K["error"] and bad.append(f"通信の失敗 {K['error']} 回"); K["買う所の失敗"] and bad.append("買う所でプログラムがつまずいた(記録の error の行を見る)"); K["history_raw"] and bad.append("買えた取引が、その回の履歴に見つからなかった(返事は記録の history_raw の行)"); K["odd"] and bad.append(f"読めない形の値がある({K['odd']} 件まで記録)"); K["history_http"] and bad.append(f"履歴を取れなかった回がある({K['history_http']})"); cut = F.skipped(); cut and print("  使えない行:", cut)
    jd = lambda t: t.astimezone(JST).date() if t else None; ids = {r["trade_id"] for r in F.both(root, "mid_trades_demo") if r["ok"] == "1"}; quiet = {h["trade_action_id"] for k in T for d, v in T[k].items() for h in [found(k, d, v, H)] if v[0] == "返事なし" and h}
    x = [i for i, h in H.items() if i not in ids | quiet and jd(F.when(h["start_time"])) == d0]; x and bad.append(f"注文の表に無い取引が、履歴の表に {len(x)} 本ある")
    print("気になる所:", " / ".join(bad) if bad else "なし"); return bad
def days(root, *S, now=None):
    """渡した日付を 1 つずつ見る"""
    return [(print(s), day(root, s, now))[1] for s in S]
def judge(leg, root, fx, dv, go=False, trial=False, final=False, today=None):
    """登録の (a)〜(d)。脚ごとに 1 回だけ"""
    L = LEG[leg]; T, H = table(root), history(root); days = counted(leg, T); full = len(days) >= L["need"]; days = days[:L["need"]]; over = (today or dt.datetime.now(JST).date()) > BUY[1]
    if not days: sys.exit(f"{leg}: 数える日が 1 日も無い(記録の置き場の名前を確かめる)")
    if not full and not over and not trial: sys.exit(f"まだ数えない: 数える日 {len(days)} / {L['need']}")
    import q303_forward as Q
    fdir, ddir = ([] if x == "-" else [y.rstrip("/") + "/" for y in x.split(",")] for x in (fx, dv)); X = Q.Px(L["p"], fdir, ddir); ix = lambda d, k: Q.at(d, L["z"], *L[k])
    P = parts(leg, days, T, H); gone = [str(d) for d in P["got"] if any(h is None for h in ([H.get(i) for i in T[leg][d][1]] or [P["hit"][d]]))]; lack = [str(d) for d in P["got"] if min(X.v[ix(d, k)] for k in ("at", "judge")) < 0]; twice = [str(d) for d in days if len(T[leg][d][1]) > 1]; odd = [str(d) for d in P["got"] if P["hit"][d] and not right_end(leg, d, P["hit"][d])]
    print(f"{leg}: 数える日 {len(days)}({days[0]}〜{days[-1]})・買えた {len(P['got'])} 日\n  履歴に無い {gone or 'なし'}・公開の値が無い {lack or 'なし'}・2 本買えた日 {twice or 'なし'}・判定の時刻が決まりと違う {odd or 'なし'}・使えない行 {F.skipped() or 'なし'}")
    if X.end < ix(days[-1], "judge"): print("  公開の値が、最後の数える日まで届いていない → 取り直してから(FXCM の 1 週間分は、次の月曜の 14:10 ごろ)"); return None
    if (gone or lack) and not final: print("  足りないものがある → そろえてから(もうそろわないと確かめた時だけ --final)"); return None
    if not go: print("(--go を付けると、数えて結果を残す)"); return None
    files = [os.path.join(root, f"mid_{k}_demo{b}.csv") for k in ("trades", "results") for b in ("", "_b")] + sorted(f for x in fdir for f in glob.glob(f"{x}{L['p']}_2027_*")) + sorted(f for x in ddir for f in glob.glob(f"{x}frx{L['p']}/2027-*"))
    with F.once(f"q306_{leg}", D(2027, 1, 12), lambda: files, trial=trial, made=(root,)) as start:
        start(); a, b, c = show(leg, P); rows = []; s = 1 if L["up"] else -1
        for d in P["got"]:
            r = P["hit"][d]
            if not r or num(r["strike"]) is None or num(r["expiration_strike"]) is None: continue
            t, u = ix(d, "at"), ix(d, "judge")
            if X.v[t] < 0 or X.v[u] < 0 or X.wide[t] or X.wide[u]: continue
            own = s * (num(r["expiration_strike"]) - num(r["strike"])) * 1e4; pub = s * int(X.v[u] - X.v[t]) / 20; rows.append((d, own, pub))
        n = len(rows); flip = [d for d, o, p in rows if (o >= .05) != (p >= .1 - 1e-9)]; dis = [p - o for _, o, p in rows]; need = -(-8 * len(days) // 10)
        if n < max(need, L["least"]) or len(days) < L["least"]: e = "?"
        else: e = "○" if st.mean(dis) <= .2 + 1e-9 and len(flip) <= L["flip"] else "×"
        print(f"  (d) 業者の値 {e}: 数えられた {n} 本(要る数 {max(need, L['least'])})" + (f"、1 本あたりの不利の平均 {st.mean(dis):+.2f} pip(線 +0.20 まで、標準誤差 {st.stdev(dis) / n ** .5 if n > 1 else 0:.2f})、勝ち負けの食い違い {len(flip)} 本(線 {L['flip']} 本まで)" if n else ""))
        z = (a, b, c, e); ans = "確かめられず" if len(days) < L["least"] else "不合格" if "×" in z else "確かめられず" if "?" in z else "合格"; print(f"答え: {leg} は {ans}  (a)〜(d) = {'・'.join(z)}" + (f"(数えた日が {len(days)} 日で、{L['least']} 日に届かない)" if len(days) < L["least"] else ""))
        off = [v for d in days for r in T[leg][d][2] for v in [num(r["clock_off_s"])] if v is not None]; rest = collections.Counter(x[0] + ("(" + x[2][-1]["note"] + ")" if x[0] == "こちら" else "") for d, x in T[leg].items() if d <= days[-1] and d not in days)
        print(f"  並べるだけ(答えには使わない): 業者の値での勝ち {sum(o >= .05 for _, o, _ in rows)} / {n} 本・時計の差 " + (f"{min(off):+.2f}〜{max(off):+.2f} 秒" if off else "-") + f"・数えなかった日 {dict(rest) or 'なし'}"); print("  1 本ごとの(業者の動き、公開の値の動き)pip", " ".join(f"{d:%m/%d}:{o:+.1f}/{p:+.1f}" for d, o, p in rows))
        print("  本番の断られ方(レートが動いた時の 213)は、お試しでは分からない。お試しの口座は 213 を出さないので、(c) が ○ でも、本番で買えるとは言えない"); return ans
if __name__ == "__main__":
    A = [x for x in sys.argv[1:] if not x.startswith("--")]; o = set(sys.argv[1:]) - set(A)
    if A[:1] == ["day"] and len(A) > 2: days(*A[1:])
    elif A[:1] == ["sum"]: summary(A[1])
    elif A[:1] == ["judge"] and len(A) == 5 and A[1] in LEG: judge(*A[1:5], go="--go" in o, trial="--try" in o, final="--final" in o)
    else: sys.exit(__doc__)
