"""Q048: 月末の値決め前 1H(ロンドン 15:00 → 16:00)は、最終営業日の前の日(T-1〜T-4)でも成り立つか。月末の調整の売買は数日に分かれるはず、という仕組みからの横展開。
向き = S&P500 の月間騰落(前の米国営業日の終値 対 前月末の終値)の逆にドルを売買。建ては +1 分。FXCM 1 分足の中値。
事前登録: T-1 の GBPUSD + USDCHF(根拠のある 2 通貨)が、全体・前半・後半とも合格線 55.63% 超、日単位の z 3.0 以上。
使い方: python3 -I q048_monthend_days.py <FXCM の置き場> <S&P の Yahoo 日足 json>
"""
import sys,csv,gzip,glob,json,datetime as dt,collections,math,bisect
F=sys.argv[1]; y=json.load(open(sys.argv[2]))["chart"]["result"][0]
sp=[(dt.datetime.utcfromtimestamp(t).date(),c) for t,c in zip(y["timestamp"],y["indicators"]["quote"][0]["close"]) if c]
spd=[d for d,_ in sp]
def sig(day):   # day の前の米国営業日の終値 対 前月末の終値
    i=bisect.bisect_left(spd,day)-1; first=dt.date(day.year,day.month,1); j=bisect.bisect_left(spd,first)-1
    if i<0 or j<0 or i<=j: return None
    return sp[i][1]/sp[j][1]-1
def bst(d):
    def ls(yy,m):
        x=dt.date(yy,m,31)
        while x.weekday()!=6: x-=dt.timedelta(days=1)
        return x
    return ls(d.year,3)<=d<ls(d.year,10)
jobs=[]  # (k, date, signal)
m=dt.date(2016,12,1)
while m<=dt.date(2026,11,1):
    nxt=dt.date(m.year+(m.month==12),m.month%12+1,1); d=nxt-dt.timedelta(days=1); bd=[]
    while len(bd)<5:
        if d.weekday()<5 and not (d.month==12 and d.day in (25,26)): bd.append(d)
        d-=dt.timedelta(days=1)
    for k,x in enumerate(bd):
        s=sig(x)
        if s is not None and s!=0: jobs.append((k,x,s))
    m=nxt
PAIRS=("GBPUSD","USDCHF","EURUSD","AUDUSD"); want={}
for k,x,s in jobs:
    e=dt.datetime(x.year,x.month,x.day,15-(1 if bst(x) else 0),1); want[(k,x)]=(e.strftime("%m/%d/%Y %H:%M"),(e+dt.timedelta(minutes=59)).strftime("%m/%d/%Y %H:%M"))
keys={v for t in want.values() for v in t}; PX={}
for p in PAIRS:
    for f in glob.glob(f"{F}/{p}_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(f,"rt")):
                if r[0][:16] in keys: PX[(p,r[0][:16])]=(float(r[1])+float(r[5]))/2
        except Exception: pass
res=collections.defaultdict(list)  # (k,pair) -> (date, up, win)
for k,x,s in jobs:
    a_t,b_t=want[(k,x)]
    for p in PAIRS:
        a,b=PX.get((p,a_t)),PX.get((p,b_t))
        if a is None or b is None or a==b: continue
        usd_down=(b>a) if p.endswith("USD") else (b<a); res[(k,p)].append((str(x),s>0,usd_down if s>0 else not usd_down))
q=1/1.9
def f(v):
    if not v: return "-"
    return "%.1f(%d)"%(100*sum(v)/len(v),len(v))
print("信号の向きに動いた割合。損益分岐 52.63 / 合格線 55.63。T-0 = 月の最終営業日")
for k in range(5):
    print("== T-%d"%k)
    for p in PAIRS:
        v=res[(k,p)]; print(" ",p,"全体",f([r[2] for r in v]),"前半",f([r[2] for r in v if r[0]<"2021-12"]),"後半",f([r[2] for r in v if r[0]>="2021-12"]),"| 株高の月",f([r[2] for r in v if r[1]]),"株安の月",f([r[2] for r in v if not r[1]]))
    by=collections.defaultdict(list)
    for p in PAIRS[:2]:
        for r in res[(k,p)]: by[r[0]].append(r[2])
    x=[sum(v)/len(v) for v in by.values()]; mu=sum(x)/len(x); sd=(sum((a-mu)**2 for a in x)/(len(x)-1))**.5
    print("  GBPUSD + USDCHF 日単位: 日数 %d 平均 %.1f%% z(対 損益分岐) %.2f"%(len(x),100*mu,(mu-q)/(sd/len(x)**.5)))
