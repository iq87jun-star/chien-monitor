"""Q088: USDJPY 00:00・02:00・05:00 HIGH(直前 4 時間に下げた日だけ、判定 06:00 JST)の建てる時刻を分単位でずらす。FXCM 1 分足の中値、同値(小数 3 桁)は負け。
使い方: python3 -I q088_usdjpy_minutes.py <FXCM の置き場> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F,CACHE=sys.argv[1:3]; BE=1/1.95; h="2021-12"; OFF=(-10,-5,-2,-1,0,1,2,5,10); LEG={"00:00":15,"02:00":17,"05:00":20}
want=set()
for hh in LEG.values():
    want.add("%02d:00"%(hh-4))
    for o in OFF: m=hh*60+o; want.add("%02d:%02d"%divmod(m,60))
want|={"20:55","20:56","20:57","20:58","20:59"}
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={}
    for fn in glob.glob(f"{F}/USDJPY_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(fn,"rt")):
                if r[0][11:16] in want: X[r[0][:16]]=(float(r[1])+float(r[5]))/2
        except Exception: pass
    json.dump(X,open(CACHE,"w"))
T=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<4:
        ds=d.strftime("%m/%d/%Y"); j=next((X[ds+" 20:%02d"%m] for m in (59,58,57,56,55) if ds+" 20:%02d"%m in X),None)
        if j:
            for lab,hh in LEG.items():
                q=X.get(ds+" %02d:00"%(hh-4))
                for o in OFF:
                    p=X.get(ds+" %02d:%02d"%divmod(hh*60+o,60))
                    if p and q and p<q: T[(lab,o)].append((str(d),round(j,3)>round(p,3)))
    d+=dt.timedelta(days=1)
def st(v):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; return 100*sum(w)/len(w),100*sum(a)/len(a),100*sum(b)/len(b),len(w)
print("勝率(前半/後半)n。損益分岐 51.28")
for lab in LEG:
    print(lab," | ".join("%+d 分 %.1f(%.1f/%.1f)n%d"%((o,)+st(T[(lab,o)])) for o in OFF))
    b=st(T[(lab,0)]); print("   定刻との差:"," ".join("%+d 分 %+.1f(%+.1f/%+.1f)"%(o,st(T[(lab,o)])[0]-b[0],st(T[(lab,o)])[1]-b[1],st(T[(lab,o)])[2]-b[2]) for o in OFF if o))
