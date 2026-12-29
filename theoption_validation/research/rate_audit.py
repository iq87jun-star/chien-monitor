#!/usr/bin/env python3
"""判定レートの監査(追補118・119)。使い方: python3 -I rate_audit.py <live_trades_real.csv> <live_trades_demo.csv> <FXCM 1 分足の場所>
外部の値 = FXCM 1 分足ミッド。建て = 約定の秒まで分足の始値→終値を補間。判定 = 判定時刻の足の始値(21:00 UTC は直前の足の終値)。
不利な向きをプラスにそろえる(pip)。CHFJPY・CADJPY・NZDJPY は合成。"""
import sys,csv,gzip,glob,collections,statistics,math,datetime as dt
real,demo,M=sys.argv[1:4]
fx=collections.defaultdict(dict)
for f in glob.glob(f"{M}/*_2026_4[3-9].csv.gz")+glob.glob(f"{M}/*_2026_5?.csv.gz")+glob.glob(f"{M}/*_2027_*.csv.gz"):
    p=f.split("/")[-1][:6]
    try:
        for r in csv.reader(gzip.open(f,"rt")):
            if r[0][:1].isdigit(): fx[p][dt.datetime.strptime(r[0][:16],"%m/%d/%Y %H:%M")]=((float(r[1])+float(r[5]))/2,(float(r[4])+float(r[8]))/2)
    except Exception: pass
SYN={"CHFJPY":("USDJPY","USDCHF","/"),"CADJPY":("USDJPY","USDCAD","/"),"NZDJPY":("NZDUSD","USDJPY","*")}
def bar(p,k):
    if p in SYN:
        a,b,op=SYN[p]; x,y=fx[a].get(k),fx[b].get(k)
        if not x or not y: return None
        return tuple((x[i]/y[i]) if op=="/" else (x[i]*y[i]) for i in (0,1))
    return fx[p].get(k)
def pip(p): return 0.01 if p.endswith("JPY") else 0.0001
def P(s): return dt.datetime.strptime(s[:19],"%Y-%m-%dT%H:%M:%S")
rows=[]
for r in csv.DictReader(open(real,encoding="utf-8-sig")):
    if r["status"]!="Closed": continue
    p=r["asset"]; hi=r["selection"].lower()=="high"; st=float(r["strike"]); ex=float(r["expiration_strike"]); t0=P(r["start_time"]); t1=P(r["expiration_time"])
    win=float(r["income"])>0; amt=float(r["amount"]); kind=r["contract"].split("|")[2]
    leg="仲値" if kind=="15M" else "月末" if kind=="1H" else ("月曜" if t0.hour in (21,22) else "EURGBP" if p=="EURGBP" else "AUDJPY02")
    per="100万版" if t0>=dt.datetime(2026,11,29) else "50万版" if t0>=dt.datetime(2026,11,25,21) else "以前"
    b0=bar(p,t0.replace(second=0)); bj=bar(p,t1) if t1.hour!=21 else None
    if bj: je=bj[0]
    else:
        bp=bar(p,t1-dt.timedelta(minutes=1)); je=bp[1] if bp else None
    e=b0[0]+(b0[1]-b0[0])*t0.second/60 if b0 else None
    sgn=1 if hi else -1
    dj=sgn*(je-ex)/pip(p) if je else None          # 判定のずれ(不利がプラス)
    de=sgn*(st-e)/pip(p) if e else None            # 建てのずれ(不利がプラス)
    extwin=((je>st)==hi and je!=st) if je else None
    mar=abs(je-st)/pip(p) if je else None
    rows.append(dict(leg=leg,per=per,p=p,win=win,amt=amt,dj=dj,de=de,extwin=extwin,mar=mar,t0=t0,st=st,ex=ex,hi=hi,t1=t1,c=r["contract"]))
def ms(x):
    x=[v for v in x if v is not None]
    if len(x)<2: return f"n={len(x)}"
    return f"n={len(x)} 平均 {statistics.mean(x):+.2f} 標準誤差 {statistics.stdev(x)/math.sqrt(len(x)):.2f} 中央値 {statistics.median(x):+.2f}"
print("全取引",len(rows),"外部と比較できた本数",sum(r["dj"] is not None for r in rows))
for name,key in (("脚別","leg"),("時期別","per")):
    print("==",name)
    for g in sorted({r[key] for r in rows}):
        R=[r for r in rows if r[key]==g]; C=[r for r in R if r["dj"] is not None]
        a=sum(1 for r in C if r["extwin"] and not r["win"]); b=sum(1 for r in C if (not r["extwin"]) and r["win"]); nm=[r for r in C if r["mar"]<1.0]
        print(f"{g}: {len(R)} 本 {sum(r['win'] for r in R)} 勝 | 判定 {ms([r['dj'] for r in C])} | 建て {ms([r['de'] for r in C])} | 食い違い 業者負け {a} / 業者勝ち {b} | 僅差(<1pip) {len(nm)} 本中 負け {sum(not r['win'] for r in nm)}")
C=[r for r in rows if r["dj"] is not None]
print("== 全体 判定",ms([r["dj"] for r in C]),"| 建て",ms([r["de"] for r in C]))
print("食い違い: 業者負け",sum(1 for r in C if r["extwin"] and not r["win"]),"/ 業者勝ち",sum(1 for r in C if (not r["extwin"]) and r["win"]))
nm=[r for r in C if r["mar"]<1.0]; print("僅差(<1pip):",len(nm),"本中 負け",sum(not r["win"] for r in nm))
for r in C:
    if abs(r["dj"])>=0.5 or (r["extwin"]!=r["win"]): print("  注目:",r["t0"],r["p"],r["leg"],"判定のずれ %+.2f 建て %+.2f 外部 %s 業者 %s 差 %.1fpip"%(r["dj"],r["de"] if r["de"] is not None else float("nan"),"勝" if r["extwin"] else "負","勝" if r["win"] else "負",r["mar"]))
# (7) お試し口座との突き合わせ
D=[r for r in csv.DictReader(open(demo,encoding="utf-8-sig")) if r["status"]=="Closed" and float(r["amount"])==1000.0]
print("== お試し口座との突き合わせ(同じ契約・同じ判定時刻。お試し側は 1,000 円の行)")
n=same=0
for r in rows:
    if r["t0"]<dt.datetime(2026,11,29): continue
    m=[d for d in D if d["contract"]==r["c"] and P(d["expiration_time"])==r["t1"] and 0<=(P(d["start_time"])-r["t0"]).total_seconds()<120]
    if not m: print("  比較なし:",r["t0"],r["c"]); continue
    d=m[0]; dx=(float(d["expiration_strike"])-r["ex"])/pip(r["p"]); ds=(float(d["strike"])-r["st"])/pip(r["p"]); n+=1; same+=abs(dx)<1e-9
    print(f"  {r['t0']} {r['p']} {r['leg']}: 判定 実 {r['ex']} / 試 {d['expiration_strike']} 差 {dx:+.1f}pip | 建て 差 {ds:+.1f}pip(お試しは {int((P(d['start_time'])-r['t0']).total_seconds())} 秒後)| 勝敗 実 {'勝' if r['win'] else '負'} / 試 {'勝' if float(d['income'])>0 else '負'}")
print("  判定レートが同一:",same,"/",n)
