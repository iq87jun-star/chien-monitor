"""Q078: 時刻イベントの直後に、直前 30 分の値動きの逆を買う(上げた → LOW、下げた → HIGH)。8 イベント × 7 通貨 × 2 商品(15 分 1.85 / 1 時間 1.90)。
FXCM 1 分足の中値(UTC)。夏時間は米国(3 月第 2 日曜〜11 月第 1 日曜)・英国 / 欧州(3 月最終日曜〜10 月最終日曜)の規則で時刻をずらす。全平日。
事前登録: 全体・前半・後半とも合格線超、日単位 z ≥ 3.5、年度別 7/10、直近 12 か月が損益分岐以上、同じイベントの別の通貨か商品でも損益分岐超。
使い方: python3 -I q078_event_reversal.py <FXCM の置き場> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F,CACHE=sys.argv[1:3]; h="2021-12"
def nth_sun(y,m,n):
    d=dt.date(y,m,1); d+=dt.timedelta(days=(6-d.weekday())%7); return d+dt.timedelta(days=7*(n-1))
def last_sun(y,m):
    d=dt.date(y,m+1,1)-dt.timedelta(days=1); return d-dt.timedelta(days=(d.weekday()+1)%7)
def us_dst(d): return nth_sun(d.year,3,2)<=d<nth_sun(d.year,11,1)
def uk_dst(d): return last_sun(d.year,3)<=d<last_sun(d.year,10)
# (名前, 冬の UTC 時刻(分), 夏時間の規則)
EV=[("東京の寄り 09:00 JST",0,None),("東京の引け 15:00 JST",360,None),("ロンドンの寄り 08:00",480,uk_dst),("ECB 参照値 14:15 CET",795,uk_dst),("NY 株の寄り 09:30 ET",870,us_dst),("NY カット 10:00 ET",900,us_dst),("ロンドン値決め 16:00",960,uk_dst),("NY 株の引け 16:00 ET",1260,us_dst)]
want=set()
for n,m,f in EV:
    for sh in ((0,60) if f else (0,)):
        for off in (-30,0,15,60): want.add("%02d:%02d"%divmod((m-sh+off)%1440,60))
BASE=("USDJPY","EURJPY","GBPJPY","EURUSD","GBPUSD","AUDUSD")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={}
    for p in BASE:
        mm={}
        for fn in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: mm[r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
        X[p]=mm
    json.dump(X,open(CACHE,"w"))
def px(p,t):
    k=t.strftime("%m/%d/%Y %H:%M")
    if p=="AUDJPY":
        a=X["AUDUSD"].get(k); u=X["USDJPY"].get(k); return a*u if a and u else None
    return X[p].get(k)
PAIRS=BASE+("AUDJPY",); PROD=(("15分",15,1.85),("1時間",60,1.90))
T=collections.defaultdict(list)   # (イベント, 通貨, 商品) -> (日付, 勝ち)
d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<5:
        for n,m,f in EV:
            mm=m-(60 if f and f(d) else 0); t0=dt.datetime(d.year,d.month,d.day)+dt.timedelta(minutes=mm)
            for p in PAIRS:
                a=px(p,t0-dt.timedelta(minutes=30)); e=px(p,t0)
                if not a or not e or a==e: continue
                for pn,L,po in PROD:
                    j=px(p,t0+dt.timedelta(minutes=L))
                    if j and j!=e: T[(n,p,pn)].append((str(d),(j<e) if e>a else (j>e)))
    d+=dt.timedelta(days=1)
def st(v,po):
    BE=1/po; w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; n=len(w); r12=[x[1] for x in v if x[0]>="2025-12"]
    yrs=collections.defaultdict(list)
    for dd,x in v: yrs[dd[:4]].append(x)
    return dict(wr=100*sum(w)/n,a=100*sum(a)/max(1,len(a)),b=100*sum(b)/max(1,len(b)),z=(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n),n=n,yr=sum(sum(y)/len(y)>BE for k,y in yrs.items() if "2017"<=k<="2026"),r12=100*sum(r12)/max(1,len(r12)))
R={k:st(v,1.85 if k[2]=="15分" else 1.90) for k,v in T.items() if len(v)>300}
print("通り数",len(R),"| 合格線 15 分 57.05 / 1 時間 55.63、損益分岐 54.05 / 52.63")
for n,m,f in EV:
    print("==",n)
    for pn,L,po in PROD:
        print("  %s:"%pn," ".join("%s %.1f(%.1f/%.1f)z%.1f"%(p[:3]+p[3:],R[(n,p,pn)]["wr"],R[(n,p,pn)]["a"],R[(n,p,pn)]["b"],R[(n,p,pn)]["z"]) for p in PAIRS if (n,p,pn) in R))
ok=[];near=[]
for k,s in R.items():
    po=1.85 if k[2]=="15分" else 1.90; line=100/po+3; be=100/po
    if min(s["wr"],s["a"],s["b"])>line and s["yr"]>=7 and s["r12"]>=be:
        sib=any(R[k2]["wr"]>be for k2 in R if k2[0]==k[0] and k2!=k)
        (ok if s["z"]>=3.5 and sib else near).append((k,s))
print("\n合格:",[(k,round(s["wr"],1),round(s["z"],1),s["n"],s["yr"],round(s["r12"],1)) for k,s in ok])
print("惜しい(勝率の条件は満たすが z 3.5 未満など):",[(k,round(s["wr"],1),round(s["z"],1),s["n"],s["yr"],round(s["r12"],1)) for k,s in near])
top=sorted(R.items(),key=lambda x:-x[1]["z"])[:8]; print("z の上位 8:",[(k,round(s["wr"],1),"%.1f/%.1f"%(s["a"],s["b"]),round(s["z"],1),s["yr"],round(s["r12"],1)) for k,s in top])
json.dump({"|".join(k):v for k,v in T.items()},open(CACHE.replace(".json","_trades.json"),"w"))
