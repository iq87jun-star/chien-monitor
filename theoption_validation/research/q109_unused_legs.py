"""Q109: 本番に入れていない候補の脚を配分に含めると良くなるか。v1.41 の形を固定し、候補 6 つを 0〜1.5 倍(基準額 10,000 円 × 2.67)で総当たり。
候補: 仲値の AUDJPY(Q075)/ EURJPY 02:00・NZDJPY 02:00(NY 時間に下げた日、Q014 ほか)/ USDCHF 05:00 下げ→HIGH(Q081)/ 水曜 07:00 × 朝の下げ(円クロス 6 通貨、Q039)/ 仲値の直前 09:40→09:55 HIGH(Q096)
使い方: q105_full_with_new.py と同じ + 環境変数 Q81T(q081 の取引)・Q94C(q094 のキャッシュ)
"""
import sys,os,io,contextlib,itertools,json,collections,datetime as dt
import numpy as np
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q105_full_with_new.py"),encoding="utf-8").read(); src=src[:src.index('print("-- 既存グループ')]
__file__=os.path.join(here,"q105_full_with_new.py"); OPS=sys.argv[5]; RAWF=sys.argv[4]
with contextlib.redirect_stdout(io.StringIO()): exec(src)
SC=2.67; B={"月曜":0.28125,"仲値":1.25,"UJ00":1.25,"UJ02":1.25,"UJ05":1.25,"AUDJPY02":1.5,"EURGBP":0.5,"EURAUD":1.5,"月末3":1,"USDCHF":1,K:2.0,"直後UJ":2.0}
base=np.array([SC*sum(B[k]*V[k][n] for k in B) for n in range(len(days))]); idx={d_:n for n,d_ in enumerate(days)}
def comp(rows,po):
    v=np.zeros(len(days)); miss=0
    for d_,w in rows:
        if d_ in idx: v[idx[d_]]+=SC*10000*((po-1) if w else -1)
        else: miss+=1
    return v,miss
CAND={}; INFO={}
CAND["仲値の AUDJPY"]=SC*np.array(V["仲値AUD"])/0.7; INFO["仲値の AUDJPY"]="(基準額 7,000 の 3 段階を 10,000 に換算)"
for nm,f in (("EURJPY 02:00","eurjpy02_10y.json"),("NZDJPY 02:00","nzdjpy02_10y.json")):
    d=json.load(open(os.path.join(here,"data",f))); CAND[nm],m=comp([(k,v[0]) for k,v in d.items() if v[1] and "2016-12"<=k<"2026-09"],1.95); INFO[nm]="日付の不一致 %d"%m
T=json.load(open(os.environ["Q81T"])); CAND["USDCHF 05:00"],m=comp([(a,b) for a,b in T["USDCHF|05:00|下げ→HIGH"] if a<"2026-09"],1.95); INFO["USDCHF 05:00"]="日付の不一致 %d"%m
RAW=json.load(open(RAWF))
def g(p,d_,hh,mins):
    ds=d_.strftime("%m/%d/%Y"); return next((RAW[p][ds+" %02d:%02d"%(hh,mm)] for mm in mins if ds+" %02d:%02d"%(hh,mm) in RAW[p]),None)
def cross(nm,d_,hh,mins):
    if nm=="AUDJPY": a,u=g("AUDUSD",d_,hh,mins),g("USDJPY",d_,hh,mins); return a*u if a and u else None
    if nm in ("CHFJPY","CADJPY"): c,u=g("USD"+nm[:3],d_,hh,mins),g("USDJPY",d_,hh,mins); return u/c if c and u else None
    return g(nm,d_,hh,mins)
rows=[]; d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()==2:   # 水曜 07:00 JST = 火曜 22:00 UTC。06:00(火曜 20:59 UTC)→ 07:00 に下げていれば HIGH、判定は水曜 20:59 UTC
        t=d-dt.timedelta(days=1)
        for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY","CHFJPY","CADJPY"):
            q,e,j=cross(p,t,20,(59,58,57,56,55)),cross(p,t,22,(0,1,2,3,4,5)),cross(p,d,20,(59,58,57,56,55))
            if q and e and j and e<q: rows.append((str(d),round(j,3)>round(e,3)))
    d+=dt.timedelta(days=1)
CAND["水曜 07:00(朝の下げ)"],m=comp(rows,1.95); INFO["水曜 07:00(朝の下げ)"]="%d 本・勝率 %.1f%%・日付の不一致 %d"%(len(rows),100*sum(w for _,w in rows)/len(rows),m)
sys.path.insert(0,OPS); import to_live as L
X94=json.load(open(os.environ["Q94C"])); rows=[]; d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()<5 and L.is_gotobi(d):
        for p in ("USDJPY","EURJPY","GBPJPY"):
            a=next((X94[p].get(d.strftime("%m/%d/%Y")+" 00:%02d"%mm) for mm in (40,41,42) if X94[p].get(d.strftime("%m/%d/%Y")+" 00:%02d"%mm)),None); b=next((X94[p].get(d.strftime("%m/%d/%Y")+" 00:%02d"%mm) for mm in (55,56,57) if X94[p].get(d.strftime("%m/%d/%Y")+" 00:%02d"%mm)),None)
            if a and b: rows.append((str(d),round(b,3)>round(a,3)))
    d+=dt.timedelta(days=1)
CAND["仲値の直前"],m=comp(rows,1.85); INFO["仲値の直前"]="%d 本・勝率 %.1f%%・日付の不一致 %d"%(len(rows),100*sum(w for _,w in rows)/len(rows),m)
names=list(CAND); Xc=np.array([CAND[k] for k in names]); hi=next(n for n,d_ in enumerate(days) if d_>=h); h3=next(n for n,d_ in enumerate(days) if d_>="2023-09"); nm_=len(set(d_[:7] for d_ in days))
def dd(P):
    c=np.cumsum(P,axis=-1); pk=np.maximum.accumulate(np.maximum(c,0),axis=-1); return (pk-c).max(axis=-1)
def effs(P): return np.array([P.sum(axis=-1)/dd(P),P[...,:hi].sum(axis=-1)/dd(P[...,:hi]),P[...,hi:].sum(axis=-1)/dd(P[...,hi:]),P[...,h3:].sum(axis=-1)/dd(P[...,h3:])])
e0=effs(base); print("基準(v1.41): 月 %.1f 万、落ち込み %.1f 万"%(base.sum()/nm_/1e4,dd(base)/1e4))
print("候補を 1 つだけ足す(1 本 26,700 円 = ×1.0)。単独の月平均 / 足した全体の効率の変化(全体 / 前半 / 後半 / 直近 3 年)/ 既存の脚との月次相関")
mi=[d_[:7] for d_ in days]; um=sorted(set(mi)); mb=np.array([base[[i for i,x in enumerate(mi) if x==u]].sum() for u in um])
for k,nm in enumerate(names):
    out=[]
    for w in (0.5,1.0,1.5):
        e=effs(base+w*Xc[k]); out.append("×%.1f %+.0f/%+.0f/%+.0f/%+.0f%%"%(w,*(100*(e/e0-1))))
    mc=np.array([Xc[k][[i for i,x in enumerate(mi) if x==u]].sum() for u in um])
    print("  %s: 単独 月 %.1f 万(前半 %.1f / 後半 %.1f)| %s | 相関 %+.2f | %s"%(nm,Xc[k].sum()/nm_/1e4,Xc[k][:hi].sum()/len(set(mi[:hi]))/1e4,Xc[k][hi:].sum()/len(set(mi[hi:]))/1e4," | ".join(out),np.corrcoef(mb,mc)[0,1],INFO[nm]))
grid=(0,0.5,1.0,1.5); W=np.array(list(itertools.product(grid,repeat=len(names)))); P=base+W@Xc; E=effs(P)/e0[:,None]
rob=E[:3].min(axis=0); top=np.argsort(-rob)[:5]; print("総当たり(4,096 通り)。全体・前半・後半の改善の最小値が大きい順:")
for j in top:
    sc=dd(base)/dd(P[j]); print("   "+(" ".join("%s×%.1f"%(n,x) for n,x in zip(names,W[j]) if x) or "(何も足さない)")+" | 効率 %+.0f/%+.0f/%+.0f/%+.0f%% | 落ち込みを揃えた月 %.1f 万"%(*(100*(E[:,j]-1)),P[j].sum()/nm_*sc/1e4))
ok=(E[:3]>=1.03).all(axis=0); print("全体・前半・後半とも +3%% 以上: %d 通り。その平均の倍率: %s"%(ok.sum()," ".join("%s %.2f"%(n,W[ok][:,k].mean()) for k,n in enumerate(names)) if ok.sum() else "-"))
