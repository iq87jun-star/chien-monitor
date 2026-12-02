"""Q069・Q070: USDJPY の NY 時間 3 本(00:00・02:00・05:00 JST HIGH、直前 4 時間に下げた日だけ)を、下げ幅(Q069)と主因(Q070)で分ける。
Q069: 下げ幅(対数)が、その脚の過去 250 回の発注日の中央値より大きいか(先読みなし)。
Q070: 円高が主因(EURJPY・GBPJPY・AUDJPY の平均の下げ > EURUSD・GBPUSD・AUDUSD の平均の上げ)か、ドル安が主因か。指数は FXCM の時間足から合成。
勝敗は Dukascopy 時間足の中値(建て = 時間足の始値、判定 = 21:00 UTC の始値)。火〜金の商品。
事前登録: 3 本合わせた差 +4pt 以上・前半後半とも同じ向き・日単位の z ≥ 2.5・3 本とも同じ向き → 配分(×1.25 / ×0.75)を portfolio.py で確認。
使い方: python3 -I q069_usdjpy_size_driver.py <bid の時間足> <ask の時間足> <q067 キャッシュ(FXCM)>
"""
import sys,os,csv,gzip,json,math,datetime as dt,collections,statistics
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
def rd(f): return {dt.datetime.strptime(r["timestamp"][:19],"%Y-%m-%d %H:%M:%S"):float(r["open"]) for r in csv.DictReader(gzip.open(f,"rt")) if float(r["volume"])>0}
B=rd(sys.argv[1]); A=rd(sys.argv[2]); M={k:(B[k]+A[k])/2 for k in B if k in A}; F=json.load(open(sys.argv[3]))
BE=1/1.95; h="2021-12"; LEG={6:"00:00",4:"02:00",1:"05:00"}
def fx(b,t): return F[b].get(t.strftime("%m/%d/%Y %H:%M"))
def driver(t0,t1):
    v=[[fx(b,t) for b in ("USDJPY","EURJPY","GBPJPY","AUDUSD")] for t in (t0,t1)]
    if None in v[0] or None in v[1]: return None
    def parts(u,e,g,a): return (math.log(e),math.log(g),math.log(a*u)),(math.log(e/u),math.log(g/u),math.log(a))
    j0,u0=parts(*v[0]); j1,u1=parts(*v[1])
    yen=-sum(y-x for x,y in zip(j0,j1))/3; usd=sum(y-x for x,y in zip(u0,u1))/3   # 円高の大きさ / ドル安の大きさ
    return yen>usd
T=collections.defaultdict(list)   # k -> (日付(判定日 UTC), 勝ち, 下げ幅, 大か, 円高が主因か)
d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        x=dt.datetime(d.year,d.month,d.day,21); j=M.get(x)
        if j:
            for k in LEG:
                e=x-dt.timedelta(hours=k); r=e-dt.timedelta(hours=4); p=M.get(e); q=M.get(r)
                if p and q and p<q and j!=p:
                    sz=math.log(q/p); prev=[t[2] for t in T[k][-250:]]
                    big=None if len(prev)<50 else sz>statistics.median(prev)
                    T[k].append((str(d),j>p,sz,big,driver(r,e)))
    d+=dt.timedelta(days=1)
def wr(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-"
def daydiff(rows,col):
    """日単位: 同じ日の複数本は平均して 1 回。あり/なしが混ざる日は別々に数える"""
    g={True:collections.defaultdict(list),False:collections.defaultdict(list)}
    for dd,w,sz,b,dr in rows:
        c=(b,dr)[col]
        if c is not None: g[c][dd].append(w)
    a=[sum(v)/len(v) for v in g[True].values()]; b=[sum(v)/len(v) for v in g[False].values()]
    if len(a)<2 or len(b)<2: return 0,0
    da=sum(a)/len(a)-sum(b)/len(b); se=math.sqrt(statistics.pvariance(a)/len(a)+statistics.pvariance(b)/len(b)); return 100*da,da/se
for col,name,la,lb in ((0,"Q069 下げ幅","大","小"),(1,"Q070 主因","円高","ドル安")):
    print("== %s(勝率(本数)。損益分岐 51.28)"%name)
    allr=[]
    for k,lab in LEG.items():
        s=[t for t in T[k] if (t[3],t[4])[col] is not None]; allr+=s
        f=lambda c,lo,hi:wr([t[1] for t in s if (t[3],t[4])[col]==c and lo<=t[0]<hi])
        print(lab,"| %s 全体 %s 前半 %s 後半 %s | %s 全体 %s 前半 %s 後半 %s"%(la,f(True,"0","9"),f(True,"0",h),f(True,h,"9"),lb,f(False,"0","9"),f(False,"0",h),f(False,h,"9")))
    for lo,hi,lab in (("0","9","全体"),("0",h,"前半"),(h,"9","後半")):
        s=[t for t in allr if lo<=t[0]<hi]; dfp,z=daydiff(s,col)
        print("3 本合計",lab,la,wr([t[1] for t in s if (t[3],t[4])[col]]),lb,wr([t[1] for t in s if not (t[3],t[4])[col]]),"日単位の差 %+.1fpt z %.2f"%(dfp,z))
    yrs=collections.defaultdict(lambda:[[],[]])
    for t in allr: yrs[t[0][:4]][0 if (t[3],t[4])[col] else 1].append(t[1])
    print("年別の差:"," ".join("%s %+.0f"%(y,100*(sum(a)/len(a)-sum(b)/len(b))) for y,(a,b) in sorted(yrs.items()) if a and b))
# 配分の確認(基準 = 現行 + USDJPY 3 本 各 10,000)
rows,me=pf.load()
def ser(col=None,hi_m=1.25,lo_m=0.75,stake=10000):
    ex=collections.defaultdict(float)
    for k in LEG:
        for dd,w,sz,b,dr in T[k]:
            c=None if col is None else (b,dr)[col]; m=1.0 if c is None else (hi_m if c else lo_m)
            x=dt.datetime.fromisoformat(dd+" 21:00:00")-dt.timedelta(hours=k)+dt.timedelta(hours=9); ex[str(x.date())]+=stake*m*(0.95 if w else -1)
    return ex
def show(name,ex):
    out=[]
    for lo,hi in (("2016-12","2026-09"),("2016-12","2021-12"),("2021-12","2026-09")):
        a=pf.stats(pf.series(rows,me,sizing=True,extra=ex),1,lo,hi); out.append("月 %d DD %d"%(a["月平均"],a["最大DD"]))
    print(name.ljust(26),"全体",out[0],"| 前半",out[1],"| 後半",out[2])
print("== 配分(1 倍の基準額。現行 + USDJPY 3 本 各 10,000)")
show("基準(一律)",ser()); show("下げ幅 大×1.25/小×0.75",ser(0)); show("下げ幅 大×0.75/小×1.25",ser(0,0.75,1.25)); show("主因 円高×1.25/ドル安×0.75",ser(1)); show("主因 円高×0.75/ドル安×1.25",ser(1,0.75,1.25)); show("ドル安が主因の日は見送り",ser(1,1.0,0.0)); show("円高が主因の日は見送り",ser(1,0.0,1.0))
