"""Q077: ゴトー日以外の平日の 09:55 LOW → 10:05(15M)。条件 = 09:30 → 09:55 に自身が上げた、かつ前の米国の取引日の S&P500 が上げた。
USDJPY・EURJPY・GBPJPY・CHFJPY・CADJPY。FXCM 1 分足の中値。信号が 1 つ・無しの日、ゴトー日(照合)も並べる。
事前登録: 2 つそろった日が 全体・前半・後半とも 57.05% 超、日単位 z ≥ 3.0、年度別 7/10、直近 12 か月 54.05% 以上。
使い方: python3 -I q077_nongotobi_nakane.py <FXCM の置き場> <キャッシュ json> <to_live_ops.py のある場所> <gspc.json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F,CACHE,OPS,SPX=sys.argv[1:5]; sys.path.insert(0,OPS); import to_live_ops as t
BE=1/1.85; h="2021-12"
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={}
    for p in ("USDJPY","EURJPY","GBPJPY","USDCHF","USDCAD"):
        m={}
        for f in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(f,"rt")):
                    if r[0][11:16] in ("00:30","00:55","01:05"): m[r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
        X[p]=m
    json.dump(X,open(CACHE,"w"))
def px(p,d,hm):
    k=d.strftime("%m/%d/%Y")+" "+hm
    if p in ("CHFJPY","CADJPY"):
        u=X["USDJPY"].get(k); c=X["USD"+p[:3]].get(k); return u/c if u and c else None
    return X[p].get(k)
y=json.load(open(SPX))["chart"]["result"][0]; cl=[(dt.datetime.fromtimestamp(ts,dt.timezone.utc).date(),c) for ts,c in zip(y["timestamp"],y["indicators"]["quote"][0]["close"]) if c]
def spx_up(day):
    i=max((i for i,(dd,c) in enumerate(cl) if dd<day),default=None)
    return None if i is None or i<1 or (day-cl[i][0]).days>5 else cl[i][1]>cl[i-1][1]
T=[]   # (日付, 通貨, 勝ち, ゴトー日, 上げ, 株高)
d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<5 and not t.is_jp_holiday(d):
        s=spx_up(d); gtb=t.is_gotobi(d)
        for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
            q=px(p,d,"00:30"); e=px(p,d,"00:55"); j=px(p,d,"01:05")
            if q and e and j and e!=j and s is not None: T.append((str(d),p,j<e,gtb,e>q,s))
    d+=dt.timedelta(days=1)
def wr(v): return "%.1f%%(%d)"%(100*sum(v)/len(v),len(v)) if v else "-"
def dayz(rows):
    g=collections.defaultdict(list)
    for r in rows: g[r[0]].append(r[2])
    v=[sum(x)/len(x) for x in g.values()]; m=sum(v)/len(v); sd=math.sqrt(sum((x-m)**2 for x in v)/len(v)); return (m-BE)/(sd/math.sqrt(len(v))),len(v)
for lab,gt in (("ゴトー日(照合)",True),("ゴトー日以外",False)):
    print("==",lab)
    for name,fn in (("2 つそろう",lambda r:r[4] and r[5]),("上げだけ",lambda r:r[4] and not r[5]),("株高だけ",lambda r:(not r[4]) and r[5]),("どちらも無し",lambda r:not r[4] and not r[5]),("条件なし",lambda r:True)):
        s=[r for r in T if r[3]==gt and fn(r)]; z,nd=dayz(s)
        print("  %s 全体 %s 前半 %s 後半 %s | 日 %d z %.2f"%(name.ljust(8),wr([r[2] for r in s]),wr([r[2] for r in s if r[0]<h]),wr([r[2] for r in s if r[0]>=h]),nd,z))
s=[r for r in T if not r[3] and r[4] and r[5]]
yrs=collections.defaultdict(list)
for r in s: yrs[r[0][:4]].append(r[2])
print("ゴトー日以外・2 つそろう 年別:"," ".join("%s %.0f(%d)"%(y_,100*sum(v)/len(v),len(v)) for y_,v in sorted(yrs.items())),"| 損益分岐超 %d/10"%sum(sum(v)/len(v)>BE for y_,v in yrs.items() if "2017"<=y_<="2026"))
print("直近 12 か月(2025-12〜):",wr([r[2] for r in s if r[0]>="2025-12"]))
for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"): print("  ",p,wr([r[2] for r in s if r[1]==p]),"前半",wr([r[2] for r in s if r[1]==p and r[0]<h]),"後半",wr([r[2] for r in s if r[1]==p and r[0]>=h]))
wd=collections.defaultdict(list)
for r in s: wd[dt.date.fromisoformat(r[0]).weekday()].append(r[2])
print("曜日別:"," ".join("%s %s"%("月火水木金"[k],wr(v)) for k,v in sorted(wd.items())))
json.dump([r for r in T if not r[3]],open(CACHE.replace(".json","_trades.json"),"w"))
