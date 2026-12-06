"""期間別の最適版を、お試し口座の記録(各 1,000 円)に配分を掛けて比べる(追補225、to_live v1.42 以降)。
使い方: python3 -I version_scores.py <live_entries_real.csv> <live_entries_demo.csv> <live_trades_demo.csv> [開始日 既定 2026-12-07]
- 勝敗と倍率はお試し口座の約定(live_trades_demo.csv)から。賭け金は「実口座がその日に使った額(v1.41)× 版の配分 ÷ v1.41 の配分 × 版の全体倍率 ÷ v1.41 の全体倍率」。
  実口座が買えなかった脚(拒否)は、お試し口座で買えていれば「その日の基準の賭け金」で数える(版の比較が目的のため)。
- 未採用の候補: 02:00・05:00 の脚は note の down4h=1 の日だけ数える。仲値の AUDJPY はその日の仲値の実口座の平均の賭け金に合わせる。仲値の直前・水曜 07:00 は 1 本 21,400 円 × 配分。
- 実口座が条件で見送った脚(_SK)は、どの版でも賭け金 0(条件は共通)。別表で「条件を外していたら」の勝敗だけ出す。
"""
import sys,csv,json,os,collections
RE,DE,DT=sys.argv[1:4]; START=sys.argv[4] if len(sys.argv)>4 else "2026-12-07"
VJ=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"versions.json"),encoding="utf-8")); G=VJ["groups"]; BASE=VJ["base_scale"]*10000
V141=VJ["versions"]["v1.41(10 年最適・本番)"]
def rd(p): return list(csv.DictReader(open(p,encoding="utf-8-sig")))
def group(i):
    if i.endswith("_N6"): return "月曜"
    if i.endswith("_NK"): return "仲値"
    if i in ("USDJPY_00","USDJPY_02","USDJPY_05"): return "USDJPY"
    if i=="AUDJPY_02": return "AUDJPY02"
    if i.startswith("EURGBP"): return "EURGBP"
    if i=="EURAUD_08": return "EURAUD"
    if i.endswith("_ME"): return "月末の直前"
    if i.endswith("_MP"): return "月末の直後"
CAND={"AUDJPY_NKD":"仲値の AUDJPY","EURJPY_02D":"EURJPY 02:00","NZDJPY_02D":"NZDJPY 02:00","USDCHF_05D":"USDCHF 05:00"}
def cand(i): return CAND.get(i) or ("仲値の直前" if i.endswith("_NPD") else "水曜 07:00(朝の下げ)" if i.endswith("_W7D") else None)
T={r["trade_action_id"]:r for r in rd(DT)}
real=collections.defaultdict(float)
for r in rd(RE):
    try: real[(r["date"],r["strategy_id"])]+=float(r["stake"] or 0)
    except ValueError: pass
nk_avg={}
for (d,i),s in real.items():
    if i.endswith("_NK") and s>0: nk_avg.setdefault(d,[]).append(s)
nk_avg={d:sum(v)/len(v) for d,v in nk_avg.items()}
rows=[]; skipped=[]; pending=0
for r in rd(DE):
    d,i,tid=r["date"],r["strategy_id"],r["trade_id"]
    if d<START or not tid or i.endswith("_SP"): continue
    t=T.get(tid)
    if not t: pending+=1; continue
    win=float(t["income"] or 0)>0; u=(float(t["payout_multiplier"])-1) if win else -1.0
    if i.endswith("_SK"): skipped.append((d,i[:-3],win)); continue
    rows.append((d,i,u,win,r.get("note","")))
res={nm:collections.defaultdict(float) for nm in VJ["versions"]}; cnt=collections.Counter(); wins=collections.Counter()
for d,i,u,win,note in rows:
    g=group(i); c=cand(i); key=g or c
    if key is None: continue
    cnt[key]+=1; wins[key]+=win
    for nm,v in VJ["versions"].items():
        k=v["scale"]/V141["scale"]
        if g:
            s=real.get((d,i),0.0)*v["group_w"][G.index(g)]/V141["group_w"][G.index(g)]*k
        else:
            w=v["cand_w"].get(c,0.0)
            if not w: continue
            if c in ("EURJPY 02:00","NZDJPY 02:00","USDCHF 05:00"):
                if "down4h=1" not in note: continue
                s=BASE*w*v["scale"]
            elif c=="仲値の AUDJPY": s=nk_avg.get(d,0.0)*w*k
            else: s=BASE*w*v["scale"]
        res[nm][d]+=s*u
print("期間: %s 〜、お試し口座の約定 %d 本(結果待ち %d 本)"%(START,len(rows),pending))
print("版 | 累計の損益 | 計算上の月平均 | 取引のあった日数 | いちばん悪い日")
for nm,v in VJ["versions"].items():
    x=res[nm]; print("%s | %+d | %d | %d | %d"%(nm,round(sum(x.values())),v["calc_month"],len(x),round(min(x.values())) if x else 0))
print("脚の種類ごとの勝敗(お試し口座):"," / ".join("%s %d 勝 %d 敗"%(k,wins[k],cnt[k]-wins[k]) for k in cnt))
if skipped:
    c2=collections.Counter(); w2=collections.Counter()
    for d,i,win in skipped: c2[i]+=1; w2[i]+=win
    print("実口座が条件で見送った脚を買っていたら:"," / ".join("%s %d 勝 %d 敗"%(k,w2[k],c2[k]-w2[k]) for k in c2))
