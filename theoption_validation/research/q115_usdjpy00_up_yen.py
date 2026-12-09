"""Q115: USDJPY 00:00 JST HIGH を「直前 4 時間に上げ、円安が主因の日」に広げる。主因は本番(uj_driver)と同じ考え方。配分は q109_unused_legs.py の前半を再利用して v1.41 に足す。
使い方: q109_unused_legs.py と同じ(EA_ARGS・UJ_CACHE・Q81T・Q94C と引数)
"""
import sys,os,io,contextlib,json,math,datetime as dt,collections
import numpy as np
here=os.path.dirname(os.path.abspath(__file__)); s9=open(os.path.join(here,"q109_unused_legs.py"),encoding="utf-8").read(); s9=s9[:s9.index("e0=effs(base)")]
__file__=os.path.join(here,"q109_unused_legs.py")
with contextlib.redirect_stdout(io.StringIO()): exec(s9)
Hh=json.load(open(os.environ["EA_ARGS"].split()[1])); BE=1/1.95
def hx(p,d,hh): return Hh[p].get(d.strftime("%m/%d/%Y")+" %02d:00"%hh)
def jd(d): return next((RAW["USDJPY"][d.strftime("%m/%d/%Y")+" 20:%02d"%m] for m in (59,58,57,56,55) if d.strftime("%m/%d/%Y")+" 20:%02d"%m in RAW["USDJPY"]),None)
def rep(lab,v):
    w=[x[1] for x in v]; n=len(w); a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; r12=[x[1] for x in v if x[0]>="2025-12"]; yrs=collections.defaultdict(list)
    for d_,x in v: yrs[d_[:4]].append(x)
    print("  %s %.1f%%(前半 %.1f / 後半 %.1f)n %d z %.2f 年 %d/10 直近 12 か月 %.1f(%d)"%(lab.ljust(18),100*sum(w)/n,100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),n,(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n),sum(sum(y)/len(y)>BE for k,y in yrs.items() if "2017"<=k<="2026"),100*sum(r12)/max(1,len(r12)),len(r12)))
T=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        j=jd(d); p,q=hx("USDJPY",d,15),hx("USDJPY",d,11)
        v=[hx(x,d,hh) for x in ("EURJPY","GBPJPY","AUDUSD") for hh in (15,11)]
        if j and p and q and p>q and all(v):
            uj=math.log(p/q); ej=math.log(v[0]/v[1]); gj=math.log(v[2]/v[3]); au=math.log(v[4]/v[5]); aj=au+uj
            yen=(ej+gj+aj)/3; usd=-((ej-uj)+(gj-uj)+au)/3; w=round(j,3)>round(p,3); dstr=str(d+dt.timedelta(days=1))   # 建ては翌日の JST 00:00
            T["上げた日すべて"].append((dstr,w)); T["円安が主因" if yen>usd else "ドル高が主因"].append((dstr,w))
    d+=dt.timedelta(days=1)
print("USDJPY 00:00 HIGH × 直前 4 時間に上げた日(損益分岐 51.28、基準 54.28)")
for k in ("上げた日すべて","円安が主因","ドル高が主因"): rep(k,T[k])
comp=np.zeros(len(days)); miss=0
for d_,w in T["円安が主因"]:
    if d_ in idx: comp[idx[d_]]+=SC*10000*(0.95 if w else -1)
    else:
        prev=str(dt.date.fromisoformat(d_)-dt.timedelta(days=1))
        if prev in idx: comp[idx[prev]]+=SC*10000*(0.95 if w else -1)
        else: miss+=1
e0=effs(base); print("v1.41 に足す(1 本 26,700 円。日付の不一致 %d): 単独の月平均 %.1f 万(前半 %.1f / 後半 %.1f)"%(miss,comp.sum()/nm_/1e4,comp[:hi].sum()/len(set(d_[:7] for d_ in days[:hi]))/1e4,comp[hi:].sum()/len(set(d_[:7] for d_ in days[hi:]))/1e4))
for wgt in (0.5,1.0,1.5):
    e=effs(base+wgt*comp); P=base+wgt*comp; print("  ×%.1f: 効率の変化 全体 %+.1f%% / 前半 %+.1f%% / 後半 %+.1f%% / 直近 3 年 %+.1f%% | 月 %.1f 万・落ち込み %.1f 万"%(wgt,*(100*(e/e0-1)),P.sum()/nm_/1e4,dd(P)/1e4))
