"""Q067b: Q067 で残った IG 証券の回号の確認と、IG の 23 時間物(当日)での月曜の脚。
(1) IG 2 時間の最終回(冬 05:00→07:00 JST、夏 04:00→06:00 = NY 15:00→17:00)。判定値を「NY の終値の直前(:59 の終値)」に替えても成り立つか(終値の瞬間はスプレッドが開くため)。開始が 1 時間遅れた場合(残り 1 時間で購入)も。
(2) IG 当日(23 時間)の月曜 10:00 開始 → 火曜 09:00 判定(夏は 9:00 → 8:00)で、円クロス HIGH。全週 / 金曜に下げた週。
使い方: python3 -I q067b_ig_checks.py <FXCM の置き場> <q067 キャッシュ> <:59 用キャッシュ>
"""
import sys,os,csv,gzip,glob,json,datetime as dt,math,collections
F,C,C2=sys.argv[1:4]; M=json.load(open(C)); h="2021-12"
if os.path.exists(C2): L=json.load(open(C2))
else:
    L={}
    for b in ("USDJPY","EURJPY","GBPJPY","AUDUSD"):
        m={}
        for f in glob.glob(f"{F}/{b}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(f,"rt")):
                    if r[0][11:16] in ("20:59","21:59","20:58","21:58"): m[r[0][:16]]=(float(r[4])+float(r[8]))/2
            except Exception: pass
        L[b]=m
    json.dump(L,open(C2,"w"))
def get(src,p,t):
    k=t.strftime("%m/%d/%Y %H:%M")
    if p=="AUDJPY":
        a,b=src["AUDUSD"].get(k),src["USDJPY"].get(k); return a*b if a and b else None
    return src[p].get(k)
def us_dst(d):
    def nth(y,m,n):
        x=dt.date(y,m,1); x+=dt.timedelta(days=(6-x.weekday())%7); return x+dt.timedelta(days=7*(n-1))
    return nth(d.year,3,2)<=d<nth(d.year,11,1)
def stat(v,be=0.53):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]
    return "%.1f (%.1f/%.1f) z%.1f n%d"%(100*sum(w)/len(w),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),(sum(w)/len(w)-be)/math.sqrt(be*(1-be)/len(w)),len(w))
print("(1) IG 2 時間の最終回(NY 15:00→17:00)。直前 4 時間に下げた日だけ HIGH。損益分岐 53% と仮定")
for p in ("USDJPY","AUDJPY","EURJPY","GBPJPY"):
    A=[];B=[];Cc=[];yr=collections.defaultdict(list)
    d=dt.date(2016,12,1)
    while d<=dt.date(2026,11,27):
        if d.weekday()<4:   # UTC 月〜木(金曜の NY 終値は週末なので除く)
            ce=21 if us_dst(d) else 22; st=dt.datetime(d.year,d.month,d.day,ce-2)
            a=get(M,p,st); q=get(M,p,st-dt.timedelta(hours=4)); b=get(M,p,dt.datetime(d.year,d.month,d.day,ce)); b2=get(L,p,dt.datetime(d.year,d.month,d.day,ce-1,59)) or get(L,p,dt.datetime(d.year,d.month,d.day,ce-1,58))
            a1=get(M,p,st+dt.timedelta(hours=1)); q1=get(M,p,st-dt.timedelta(hours=3))
            if a and q and a<q:
                if b: A.append((str(d),b>a))
                if b2: B.append((str(d),b2>a)); yr[str(d)[:4]].append(b2>a)
            if a1 and q1 and a1<q1 and b2: Cc.append((str(d),b2>a1))
        d+=dt.timedelta(days=1)
    print(p,"判定 = 終値の時刻の始値:",stat(A),"| 判定 = 終値の直前(:59):",stat(B),"| 1 時間遅れで購入(残り 1 時間、:59 判定):",stat(Cc))
    print("   年別(:59 判定):"," ".join("%s %.0f"%(y,100*sum(v)/len(v)) for y,v in sorted(yr.items())))
print("\n(2) IG 当日(23 時間): 月曜 10:00 JST 開始 → 火曜 09:00 判定(夏は 9:00 → 8:00)。HIGH。損益分岐 53% と仮定")
for p in ("EURJPY","AUDJPY","GBPJPY","USDJPY"):
    T=[]; d=dt.date(2016,12,5)
    while d<=dt.date(2026,11,23):
        off=1 if us_dst(d) else 0
        st=dt.datetime(d.year,d.month,d.day,1-off) if off==0 else dt.datetime(d.year,d.month,d.day,0); en=st+dt.timedelta(hours=23)
        fri=d-dt.timedelta(days=3); thu=fri-dt.timedelta(days=1)
        a=get(M,p,st); b=get(M,p,en); f1=get(M,p,dt.datetime(fri.year,fri.month,fri.day,20)); f0=get(M,p,dt.datetime(thu.year,thu.month,thu.day,20))
        if a and b and f1 and f0: T.append((str(d),b>a,f1<f0))
        d+=dt.timedelta(days=7)
    print(p,"全週:",stat([(x[0],x[1]) for x in T]),"| 金曜に下げた週:",stat([(x[0],x[1]) for x in T if x[2]]),"| 金曜に上げた週:",stat([(x[0],x[1]) for x in T if not x[2]]))
