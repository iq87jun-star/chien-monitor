"""実口座の脚を「約定した / 条件は合ったが買えなかった / 条件で見送った」に分け、買えなかった脚と見送った脚は「買っていたら」を外部の値(Deriv の公開 API の 1 分足)で出す。
見送りが当たったか(買っていたら負け = 条件が効いた)、外れたか(買っていたら勝ち = 条件が裏目)も数える。発注の記録が無い回(回線の不通で起動が止まった回)も、その日の予定の脚と突き合わせて拾う。
使い方: SSL_CERT_FILE=... python3 entry_split.py <live_entries_real.csv> <live_trades_real.csv> <開始日 YYYY-MM-DD> <to_live.py のある場所> [終了日]
返事が届かなかった注文(to_live 1.64 の「返事なし」)は、業者の約定の一覧に同じ日・同じ契約の、番号の結び付いていない取引があれば「約定」、無ければ「返事なし(買えたか不明)」として分けて数える。
注意: 外部の値は業者の値とわずかにずれる。1 pip 未満の差は「僅差」と書く。仲値の条件(上げ幅など)は外部の値では再現しないので、記録の無い仲値の回は「条件は不明」とする。
"""
import sys, csv, json, ssl, asyncio, datetime as dt, os, collections
ENT, TRD, START, OPS = sys.argv[1:5]; END = dt.date.fromisoformat(sys.argv[5]) if len(sys.argv) > 5 else None
sys.path.insert(0, OPS); import to_live as L
UTC = dt.timezone.utc; URL = "wss://api.derivws.com/trading/v1/options/ws/public"
SYN = {"CHFJPY": ("frxUSDJPY", "frxUSDCHF", -1), "CADJPY": ("frxUSDJPY", "frxUSDCAD", -1)}
CACHE = {}
async def candle_open(ws, sym, t):
    e = int(t.timestamp()); e -= e % 60; k = (sym, e)
    if k in CACHE: return CACHE[k]
    await ws.send(json.dumps({"ticks_history": sym, "start": e - 60, "end": e + 120, "style": "candles", "granularity": 60}))
    h = json.loads(await asyncio.wait_for(ws.recv(), 20)); v = None
    for c in h.get("candles") or []:
        if c["epoch"] == e: v = float(c["open"])
    if v is None and h.get("candles"): v = float(h["candles"][-1]["close"])
    CACHE[k] = v; return v
async def price(ws, pair, t):
    if pair in SYN:
        a, b, s = SYN[pair]; x, y = await candle_open(ws, a, t), await candle_open(ws, b, t)
        return None if not x or not y else (x * y if s > 0 else x / y)
    return await candle_open(ws, "frx" + pair, t)
def load(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
async def main():
    ents = load(ENT); trs = {r["trade_action_id"]: r for r in load(TRD)}
    rows = collections.defaultdict(list)
    for r in ents: rows[(r["date"], r["strategy_id"])].append(r)
    known = {r["trade_id"].strip() for r in ents if (r.get("trade_id") or "").strip()}   # 番号の分かっている取引。残りは、返事の届かなかった注文のものかもしれない
    free = {}
    for k, t in trs.items():
        if k.strip() not in known: j = dt.datetime.strptime(t["start_time"][:19].replace("T", " "), "%Y-%m-%d %H:%M:%S") + dt.timedelta(hours=9); free.setdefault((str(j.date()), t["asset"], t["contract"]), t)
    today = END or dt.datetime.now(L.JST).date(); now = dt.datetime.now(UTC)
    legs = [l for l in L.MENU if l["id"] not in L.DEMO_LEGS_FORCED]
    out = []
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
    import websockets
    async with websockets.connect(URL, ssl=ctx, open_timeout=20) as ws:
        d = dt.date.fromisoformat(START)
        while d <= today:
            for l in legs:
                if not L.is_due_today(l, d): continue
                ent_t = L.jst(d, l["entry"]).astimezone(UTC); jud_t = L.judge_utc(l, d)
                if ent_t > now: continue
                rs = rows.get((str(d), l["id"]), []); r = next((x for x in rs if x.get("trade_id")), rs[0] if rs else None)
                note = (r or {}).get("note", "")
                if r and r.get("trade_id"):
                    t = trs.get(r["trade_id"]); cat = "約定"
                    res = None if not t or t.get("status") not in ("Closed", "closed") else ("勝ち" if float(t.get("income") or 0) > 0 else "負け")
                    out.append((str(d), l["id"], cat, "合った", res or "結果待ち", "", float(r["stake"]))); continue
                if r and "返事なし" in note:
                    t = free.get((str(d), l["pair"], r.get("contract")))
                    if t:
                        res = None if t.get("status") not in ("Closed", "closed") else ("勝ち" if float(t.get("income") or 0) > 0 else "負け")
                        out.append((str(d), l["id"], "約定", "合った", res or "結果待ち", "返事は届かなかったが買えていた", 0)); continue
                if r and "見送り" in note: cat, cond = "条件で見送り", "合わなかった"
                elif r and "返事なし" in note: cat, cond = "返事なし(買えたか不明)", "合った"
                elif r: cat, cond = "買えなかった", "合った"
                else: cat, cond = "買えなかった(記録なし)", "不明"
                if jud_t > now: out.append((str(d), l["id"], cat, cond, "結果待ち", note[:30], 0)); continue
                e_t = ent_t - dt.timedelta(seconds=8) if l["kind"] == "15M" else ent_t
                pe, pj = await price(ws, l["pair"], e_t), await price(ws, l["pair"], jud_t)
                if cond == "不明" and l["kind"] == "23H" and l["pair"] in ("USDJPY", "AUDJPY"):   # 夜の脚: 直前 4 時間に下げたか(外部の値で推定)
                    p4 = await price(ws, l["pair"], ent_t - dt.timedelta(hours=4)); cond = ("合った(推定)" if pe < p4 else "合わなかった(推定)") if pe and p4 else "不明"
                if not pe or not pj: res = "不明"
                else:
                    win = (pj > pe) if l["sel"] == "HIGH" else (pj < pe); pip = abs(pj - pe) * (100 if "JPY" in l["pair"] else 10000)
                    res = ("勝ち" if win else "負け") + ("(僅差)" if pip < 1 else "")
                out.append((str(d), l["id"], cat, cond, res, note[:30], 0))
            d += dt.timedelta(days=1)
    print("日付 | 脚 | 区分 | 条件 | 結果(約定は実際、それ以外は買っていたら) | 記録")
    for o in out: print(" | ".join(str(x) for x in o[:6]))
    def wl(xs): w = sum(1 for x in xs if x.startswith("勝ち")); lo = sum(1 for x in xs if x.startswith("負け")); return f"{w} 勝 {lo} 敗" + (f"(勝率 {100*w/(w+lo):.0f}%)" if w + lo else "")
    print("\n== まとめ")
    for cat in ("約定", "返事なし(買えたか不明)", "買えなかった", "買えなかった(記録なし)", "条件で見送り"):
        xs = [o for o in out if o[2] == cat]
        if not xs: continue
        if cat == "買えなかった(記録なし)":
            for c in sorted(set(o[3] for o in xs)): print(f"{cat}・条件{c}: {len(xs and [o for o in xs if o[3]==c])} 本 {wl([o[4] for o in xs if o[3]==c])}")
        else: print(f"{cat}: {len(xs)} 本 {wl([o[4] for o in xs])}")
    sk = [o[4] for o in out if o[2] == "条件で見送り" or "合わなかった" in o[3]]
    good = sum(1 for x in sk if x.startswith("負け")); bad = sum(1 for x in sk if x.startswith("勝ち"))
    print(f"条件の働き(見送った脚): 効いた(買っていたら負け){good} 本 / 裏目(買っていたら勝ち){bad} 本")
asyncio.run(main())
