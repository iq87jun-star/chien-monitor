"""Q089: EURAUD 08:00 LOW(火〜木、19:00 UTC → 建てる時刻に EURAUD 上げ かつ AUDUSD 下げ、判定は翌 06:00 JST)の建てる時刻を分単位でずらす。
FXCM 1 分足の中値から合成(EURJPY ÷ (AUDUSD × USDJPY))。同値(小数 5 桁)は負け。
使い方: python3 -I q089_euraud_minutes.py <FXCM の置き場> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F,CACHE=sys.argv[1:3]; BE=1/1.95; h="2021-12"; OFF=(-10,-5,-2,-1,0,1,2,5,10); P=("EURJPY","AUDUSD","USDJPY")
want={"19:00"}|{"20:%02d"%m for m in range(55,60)}|{"%02d:%02d"%divmod(23*60+o,60) for o in OFF}
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def g(p,t): return X[p].get(t.strftime("%m/%d/%Y %H:%M"))
def ea(t):
    e,a,u=g("EURJPY",t),g("AUDUSD",t),g("USDJPY",t); return (e/(a*u),a) if e and a and u else (None,None)
T=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<4:
        t1=dt.datetime(d.year,d.month,d.day,21)-dt.timedelta(hours=22); t0=t1-dt.timedelta(hours=4); q,qa=ea(t0); j=None
        for m in (59,58,57,56,55):
            j,_=ea(dt.datetime(d.year,d.month,d.day,20,m))
            if j: break
        if q and j:
            for o in OFF:
                p,pa=ea(t1+dt.timedelta(minutes=o))
                if p and p>q and pa<qa: T[o].append((str(d),round(j,5)<round(p,5)))
    d+=dt.timedelta(days=1)
def st(v):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; n=len(w); return 100*sum(w)/n,100*sum(a)/len(a),100*sum(b)/len(b),n,(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n)
b0=st(T[0]); print("勝率(前半/後半)n z。損益分岐 51.28")
for o in OFF:
    s=st(T[o]); print("%+3d 分 %.1f(%.1f/%.1f)n %d z %.1f | 定刻との差 %+.1f(%+.1f/%+.1f)"%(o,s[0],s[1],s[2],s[3],s[4],s[0]-b0[0],s[1]-b0[1],s[2]-b0[2]))
# 同じ日どうしの比較(定刻で条件を満たした日だけ、建て値だけずらす)
D0={x[0] for x in T[0]}; print("定刻で条件を満たした日に限る(建て値だけずらす):")
for o in OFF:
    v=[x for x in T[o] if x[0] in D0]; s=st(v); print("%+3d 分 %.1f(%.1f/%.1f)n %d"%(o,s[0],s[1],s[2],s[3]))
