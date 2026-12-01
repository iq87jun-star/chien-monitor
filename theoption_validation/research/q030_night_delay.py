"""Q030(Q027 の横展開): 夜間の脚(月曜 07:00 HIGH・EURGBP 23:00 LOW・AUDJPY 02:00 HIGH)で、建てが定刻より遅れたときの勝率。
FXCM の 1 分足(始値の中値)。AUDJPY = AUDUSD×USDJPY、EURGBP = EURUSD÷GBPUSD で合成(NZDJPY は元データが無く対象外)。
使い方: python3 -I q030_night_delay.py <to_live.py のあるフォルダ> <FXCM の置き場>
"""
import sys,csv,gzip,glob,datetime as dt,collections
sys.path.insert(0,sys.argv[1]); import to_live as t
F=sys.argv[2]; OFF=(0,1,2,5,10,30)
SYN={"EURJPY":("EURJPY",),"AUDJPY":("AUDUSD","USDJPY","*"),"EURGBP":("EURUSD","GBPUSD","/")}
legs=[l for l in t.MENU if not l.get("gotobi") and l["pair"] in SYN]
jobs=[]; need=collections.defaultdict(set)
d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    for l in legs:
        if not t.is_due_today(l,d): continue
        e=t.jst(d,l["entry"]).astimezone(t.UTC).replace(tzinfo=None); x=t.judge_utc(l,d).replace(tzinfo=None)
        jobs.append((l,d,e,x))
        for b in SYN[l["pair"]][:2] if len(SYN[l["pair"]])>1 else SYN[l["pair"]]:
            for o in OFF: need[b].add(e+dt.timedelta(minutes=o))
            need[b].add(x)
    d+=dt.timedelta(days=1)
PX=collections.defaultdict(dict)
for b,ks in need.items():
    want={k.strftime("%m/%d/%Y %H:%M") for k in ks}
    for f in glob.glob(f"{F}/{b}_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(f,"rt")):
                if r[0][:16] in want: PX[b][r[0][:16]]=(float(r[1])+float(r[5]))/2
        except Exception: pass
def px(p,k):
    s=SYN[p]; k=k.strftime("%m/%d/%Y %H:%M")
    if len(s)==1: return PX[s[0]].get(k)
    a,b=PX[s[0]].get(k),PX[s[1]].get(k)
    if a is None or b is None: return None
    return a*b if s[2]=="*" else a/b
res=collections.defaultdict(list)
for l,d,e,x in jobs:
    j=px(l["pair"],x); es=[px(l["pair"],e+dt.timedelta(minutes=o)) for o in OFF]
    if j is None or None in es: continue
    hi=l["sel"]=="HIGH"; pip=0.01 if l["pair"].endswith("JPY") else 0.0001
    res[l["id"]].append((str(d),[ (j>a) if hi else (j<a) for a in es],[((a-es[0]) if hi else (es[0]-a))/pip for a in es]))
BE=100/1.95
print("損益分岐 %.2f / 合格線 %.2f"%(BE,BE+3))
print("脚".ljust(14),"区分".ljust(6),"n".rjust(5),*[("+%d分"%o).rjust(7) for o in OFF])
for i,rs in res.items():
    rs.sort(); h=rs[len(rs)//2][0]
    for n,sub in (("全体",rs),("前半",[r for r in rs if r[0]<h]),("後半",[r for r in rs if r[0]>=h])):
        print(i.ljust(14),n.ljust(6),str(len(sub)).rjust(5),*[("%.1f"%(100*sum(r[1][k] for r in sub)/len(sub))).rjust(7) for k in range(len(OFF))])
    print(i.ljust(14),"不利pip".ljust(6),"".rjust(5),*[("%.2f"%(sum(r[2][k] for r in rs)/len(rs))).rjust(7) for k in range(len(OFF))])
