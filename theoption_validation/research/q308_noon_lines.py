#!/usr/bin/env python3
"""Q308 の次の一手: お試しの記録(平日の昼 12:20〜12:24)に残る、ドル円 1 分のワンタッチの上と下の線を読み、「仲値の時刻の線も読む値打ちがあるか」だけを決める(買わない。合否は決めない)。決まりは追補453 の 4(線を 1 本も見る前に書いた)。
使い方: python3 -B q308_noon_lines.py windows <standby の置き場> > W.txt          … 使う 5 日ぶんの、Deriv のティックの窓の一覧(deriv/tick_fetch2.py に渡す)
        python3 -B q308_noon_lines.py read <standby の置き場> <Deriv のティックの置き場>   … 答え
幅 = 上と下の線の間隔の半分(pip。記録の half_med)。割合 = 幅 ÷(その時までの 15 分の荒さ s × √(60 秒 ÷ 15 分))。s = 5 秒ごとの値の動きの 2 乗の和の平方根(15 分あたり、pip。q308_touch.py と同じ)
見当 = 昼のワンタッチの幅 ÷ 昼のスプレッド型 3 分の幅 × 9:54:30〜9:55:00 のスプレッド型 3 分の幅、を 9:55:00 の s で割合に直したもの(2 つの商品が同じ荒さで動くと見た時の、9:55 のワンタッチの線)"""
import sys, os, glob, json, datetime as dt, statistics as st
sys.dont_write_bytecode = True
import numpy as np
import short_files as F
JST = F.JST; FIRST, LAST = dt.date(2027, 1, 5), dt.date(2027, 1, 31); NEED, DAYS = 10, 5; NEAR, SAME, TOL = .91, .9, .1; Q = (60 / 900) ** .5; TOUCH, SPREAD = "USDJPY|FD|1M|TOUCH|", "USDJPY|FD|3M|SPREAD|"
def half(root, kind, con, a="00:00:00", b="24:00:00"):
    """{日: [(時刻, 幅)]}。10 秒の区切りごとに 1 つ(上の行と下の行に同じ間隔が入るので、その真ん中)"""
    o = {}
    for p in sorted(glob.glob(os.path.join(root, f"short_quotes_demo_*_{kind}*.csv"))):
        for r in F.read(p):
            d, h, t = dt.date.fromisoformat(r["day"]), F.num(r["half_med"]), r["t_jst"]
            if r["contract"].startswith(con) and h and h > 0 and FIRST <= d <= LAST and d.weekday() < 5 and a <= t < b: o.setdefault(d, {}).setdefault(t, []).append(h)
    return {d: sorted((t, st.median(x)) for t, x in o[d].items()) for d in sorted(o)}
def lines(root): L = half(root, "noon", TOUCH); return {d: L[d] for d in [d for d in L if len(L[d]) >= NEED][:DAYS]}   # 区切りが NEED 個以上ある、はじめの DAYS 日
def sec(d, hms): h, m, s = map(int, hms.split(":")); return int(dt.datetime(d.year, d.month, d.day, h, m, s, tzinfo=JST).timestamp())
def ticks(folder):
    o = {}
    for l in open(os.path.join(folder, "frxUSDJPY.jsonl"), encoding="utf-8"):
        try: z = json.loads(l); o.update(zip(map(int, z["times"]), map(float, z["prices"])))
        except (ValueError, KeyError, TypeError): pass
    t = np.array(sorted(o), np.int64); return t, np.array([o[int(x)] for x in t])
def rough(t, v, q):
    """q(UTC の秒)までの 15 分の荒さ。10 秒以内の値がある刻みが 181 のうち 170 に満たなければ None"""
    g = q - 900 + 5 * np.arange(181); i = np.searchsorted(t, g, "right") - 1; ok = (i >= 0) & (g - t[np.maximum(i, 0)] <= 10)
    return None if ok.sum() < 170 else float(np.sqrt((np.diff(v[i[ok]]) ** 2).sum()) * 100)
def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ("windows", "read") or a[0] == "read" and len(a) < 3: sys.exit(__doc__)
    L = lines(a[1])
    if a[0] == "windows": [print("frxUSDJPY", sec(d, x) - 905, sec(d, y) + 5) for d in L for x, y in (("09:55:00", "09:55:00"), ("12:20:00", "12:24:00"))]; return
    t, v = ticks(a[2]); W, K, M, A, N, G = [], [], [], [], [], []; n3, f3 = half(a[1], "noon", SPREAD), half(a[1], "fix", SPREAD, "09:54:30", "09:55:00")
    for d, x in L.items():
        r = [(w, rough(t, v, sec(d, h))) for h, w in x]; r = [(w, s) for w, s in r if s]; m = rough(t, v, sec(d, "09:55:00"))
        if len(r) < NEED or not m: print(d, "Deriv のティックが足りない → 取り直してから、もう一度"); continue
        W.append(st.median(w for w, _ in r)); K.append(st.median(w / (s * Q) for w, s in r)); M.append(m); A += [w for w, _ in r]; n, g = ([w for _, w in z.get(d, [])] for z in (n3, f3))
        if len(n) >= NEED and g: N.append(st.median(n)); G.append(st.median(g) / (m * Q))
        print(f"{d} 区切り {len(r)} 幅 真ん中 {W[-1]:.2f}(いちばん狭い {min(w for w, _ in r):.2f}・広い {max(w for w, _ in r):.2f})pip 荒さ 昼 {st.median(s for _, s in r):.2f}・9:55 {m:.2f} 割合 {K[-1]:.2f} | スプレッド型 3 分 昼 {f'{st.median(n):.2f}' if n else 'なし'}・9:55 の前 {f'{st.median(g):.2f}' if g else 'なし'}")
    if F.skipped(): print("読めなかった行:", F.skipped())
    if len(W) < DAYS: print(f"使える日は {len(W)} 日 → {'まだ答えを出さない' if dt.datetime.now(JST).date() <= LAST else '確かめられず'}({DAYS} 日要る)"); return
    w, k, same = st.median(W), st.median(K), sum(abs(x - st.median(W)) <= TOL + 1e-9 for x in A) / len(A); fix = same >= SAME; e = w / st.median(N) * st.median(G) if len(N) >= 3 else None; r = [("9:55 の荒さで割った割合", w / (st.median(M) * Q))] if fix else [("昼の割合", k)] + ([("見当", e)] if e else [])
    print(f"幅の真ん中 {w:.2f} pip。真ん中 ±{TOL} pip に入る区切り {100 * same:.0f}% → {'(あ) 幅が決まっている' if fix else '(い) 幅が動く'}。{'・'.join(f'{n} {x:.2f}' for n, x in r)}{'' if fix or e else '・見当なし(スプレッド型の線が 3 日ぶん無い)'}(線 {NEAR})"); print("答え:", "近い → 仲値の時刻の線(1・3・5 分)を読む記録を、次にプログラムを渡す時に合わせて持ち主に出す" if min(x for _, x in r) <= NEAR + 1e-9 else "近くない → ワンタッチはここで終わり")
if __name__ == "__main__": main()
