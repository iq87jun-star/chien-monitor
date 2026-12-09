"""Q124: SQ の日(第 2 金曜)09:00 JST 建て 15M HIGH × 直前 4 時間(05:00 → 09:00)に下げた日(Q122 の惜しい結果)の本数を増やす。
 (a) 期間を前に延ばす: 2012-01〜2016-11(Q122 に使っていない期間 = 答え合わせ)。円の 4 通貨(USDJPY・EURJPY・GBPJPY・AUDJPY 合成)
 (b) 通貨を広げる(2016-12〜): CHFJPY・CADJPY(合成)と、ドルストレート(EURUSD・GBPUSD・AUDUSD・USDCHF・USDCAD、自身が下げた → HIGH)
 (c) 似た日に広げる: 第 2 金曜以外の金曜、米国の SQ(第 3 金曜)。円の 4 通貨、全期間
 基準: 15M 57.05% を全体・前半・後半とも超え、日単位 z 3.0 以上。(a) は単独で 57.05% 以上なら「再現した」と数える。
使い方: python3 -I q124_sq_more_n.py <FXCM の置き場(2016〜)> <FXCM の置き場(2012〜2016)> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections,statistics
F1,F0,CACHE=sys.argv[1:4]; P=("USDJPY","EURJPY","GBPJPY","AUDUSD","EURUSD","GBPUSD","USDCHF","USDCAD"); BE=1/1.85
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    want={"%02d:%02d"%(a,b+k) for a,b in ((20,0),(0,0),(0,15)) for k in range(3)}; X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
SYN={"AUDJPY":("AUDUSD","*"),"CHFJPY":("USDCHF","/"),"CADJPY":("USDCAD","/")}
def at(p,t):
    if p in SYN:
        o,op=SYN[p]; a,u=at(o,t),at("USDJPY",t); return (a*u if op=="*" else u/a) if a and u else None
    for k in range(3):
        v=X[p].get((t+dt.timedelta(minutes=k)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def driver(t0,t1):
    v=[[at(b,t) for b in P[:4]] for t in (t0,t1)]
    if None in v[0] or None in v[1]: return None
    u,e,g,a=[math.log(y/x) for x,y in zip(v[0],v[1])]; return -(e+g+a+u)/3 > ((e-u)+(g-u)+a)/3
R=collections.defaultdict(list); JP=("USDJPY","EURJPY","GBPJPY","AUDJPY"); d=dt.date(2012,1,6)
while d<=dt.date(2026,12,4):
    t=dt.datetime(d.year,d.month,d.day); ds=str(d); old=ds<"2016-12"; kind="SQ" if 8<=d.day<=14 else "米国の SQ(第 3 金曜)" if 15<=d.day<=21 else "その他の金曜"; per="2012-01〜2016-11" if old else "2016-12〜"
    for p in JP+("CHFJPY","CADJPY","EURUSD","GBPUSD","AUDUSD","USDCHF","USDCAD"):
        b,q,c=at(p,t),at(p,t-dt.timedelta(hours=4)),at(p,t+dt.timedelta(minutes=15))
        if not (b and q and c) or not b<q: continue
        dig=3 if p.endswith("JPY") else 5; hi=round(c,dig)>round(b,dig)
        if p in JP:
            R[(kind,per,"円の 4 通貨")].append((ds,hi)); R[(kind,"全期間 2012〜","円の 4 通貨")].append((ds,hi)); R[(kind,per,p)].append((ds,hi)); R[(kind,"全期間 2012〜",p)].append((ds,hi))
            if p=="USDJPY" and driver(t-dt.timedelta(hours=4),t): R[(kind,per,"USDJPY × 円高が主因")].append((ds,hi)); R[(kind,"全期間 2012〜","USDJPY × 円高が主因")].append((ds,hi))
        elif not old:
            g="CHFJPY・CADJPY" if p.endswith("JPY") else "ドルストレート 5 通貨"; R[(kind,per,g)].append((ds,hi)); R[(kind,per,p)].append((ds,hi))
            if p.endswith("JPY"): R[(kind,per,"円の 6 通貨")].append((ds,hi))
        if p in JP and not old: R[(kind,per,"円の 6 通貨")].append((ds,hi))
    d+=dt.timedelta(days=7)
for k in sorted(R):
    rows=R[k]
    if len(rows)<20: continue
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; sd=statistics.pstdev(dm) or 1; z=(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm)))
    ds_=sorted(D); mid=ds_[len(ds_)//2]; a=[w for d_,w in rows if d_<mid]; b=[w for d_,w in rows if d_>=mid]
    wr,wa,wb=100*sum(w for _,w in rows)/len(rows),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)); ok=min(wr,wa,wb)>=57.05 and z>=3
    print("%s | %s | %s | %.1f(前半 %.1f / 後半 %.1f)本 %d 日 %d z %.2f%s"%(k[0],k[1],k[2],wr,wa,wb,len(rows),len(dm),z," ★合格" if ok else ""))
