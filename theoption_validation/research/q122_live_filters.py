"""Q122: 本番で使っている条件を、人民元の基準値(10:15 JST)と SQ の日の朝(09:00 JST)に掛ける。FXCM 1 分足の中値、同値は負け。
本番の条件(実行前に固定):
 F1 夜の脚の条件: 直前 4 時間に下げた → HIGH(上げた → LOW も並べる)。USDJPY・EURJPY・GBPJPY・AUDJPY(合成)
 F2 主因の条件: USDJPY が直前 4 時間に下げた日を、円高が主因 / ドル安が主因 に分けて HIGH(full_form_v132.py の driver と同じ式)
 F3 仲値の条件: 直前 25 分(SQ は 30 分)に上げた + 前の米国の取引日の S&P500 が上げた。2 つ / 1 つ / 無し で LOW
 F4 月曜の条件: 月曜だけ。前の営業日の同じ時刻から下げた → HIGH(人民元のみ)
 人民元: 15M 10:15 → 10:30(基準 57.05)。SQ: 15M 09:00 → 09:15 と 1H 09:00 → 10:00(基準 55.63)。合格 = 全体・前半・後半とも基準以上、日単位 z 3.0 以上。
使い方: python3 -I q122_live_filters.py <FXCM の置き場> <キャッシュ json> <gspc.json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections,statistics
F,CACHE,SPX=sys.argv[1:4]; P=("USDJPY","EURJPY","GBPJPY","AUDUSD"); h="2021-12"
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    want={(dt.datetime(2000,1,1,a,b)+dt.timedelta(minutes=k)).strftime("%H:%M") for a,b in ((20,0),(21,15),(23,30),(0,0),(0,15),(0,50),(1,0),(1,15),(1,30)) for k in range(3)}; X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
r=json.load(open(SPX))["chart"]["result"][0]; cl=[(str(dt.datetime.fromtimestamp(t,dt.timezone.utc).date()),c) for t,c in zip(r["timestamp"],r["indicators"]["quote"][0]["close"]) if c]
def spx(day):
    prev=[i for i,(dd,c) in enumerate(cl) if dd<day]
    return None if len(prev)<2 else cl[prev[-1]][1]>cl[prev[-1]-1][1]
def at(p,t):
    if p=="AUDJPY":
        a,u=at("AUDUSD",t),at("USDJPY",t); return a*u if a and u else None
    for k in range(3):
        v=X[p].get((t+dt.timedelta(minutes=k)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def driver(t0,t1):
    v=[[at(b,t) for b in P] for t in (t0,t1)]
    if None in v[0] or None in v[1]: return None
    u,e,g,a=[math.log(y/x) for x,y in zip(v[0],v[1])]; return -(e+g+a+u)/3 > ((e-u)+(g-u)+a)/3
R=collections.defaultdict(list); JP=("USDJPY","EURJPY","GBPJPY","AUDJPY")
def run(tag,ds,t0,mins,pre,s):
    for p in JP:
        b,c,q4,qp=at(p,t0),at(p,t0+dt.timedelta(minutes=mins)),at(p,t0-dt.timedelta(hours=4)),at(p,t0-dt.timedelta(minutes=pre))
        if not (b and c): continue
        b_,c_=round(b,3),round(c,3); hi,lo=c_>b_,c_<b_
        if q4:
            for pp in (p,"4 通貨"):
                if b<q4: R[(tag,"F1 4 時間下げ → HIGH",pp)].append((ds,hi))
                if b>q4: R[(tag,"F1 4 時間上げ → LOW",pp)].append((ds,lo))
            if p=="USDJPY" and b<q4:
                dr=driver(t0-dt.timedelta(hours=4),t0)
                if dr is not None: R[(tag,"F2 下げ × 円高が主因 → HIGH" if dr else "F2 下げ × ドル安が主因 → HIGH",p)].append((ds,hi))
        if qp and s is not None:
            n=int(b>qp)+int(s)
            for pp in (p,"4 通貨"): R[(tag,"F3 仲値の条件 %d つ → LOW"%n,pp)].append((ds,lo))
last={}; d=dt.date(2016,12,1)
while d<=dt.date(2026,12,4):
    if d.weekday()<5:
        ds=str(d); s=spx(ds); t=dt.datetime(d.year,d.month,d.day,1,15); run("人民元 15M",ds,t,15,25,s)
        for p in JP:
            b,c=at(p,t),at(p,t+dt.timedelta(minutes=15))
            if b and c:
                if d.weekday()==0 and p in last and b<last[p]:
                    for pp in (p,"4 通貨"): R[("人民元 15M","F4 月曜 × 前営業日から下げ → HIGH",pp)].append((ds,round(c,3)>round(b,3)))
                last[p]=b
        if d.weekday()==4 and 8<=d.day<=14:
            t=dt.datetime(d.year,d.month,d.day); run("SQ 15M",ds,t,15,30,s); run("SQ 1H",ds,t,60,30,s)
    d+=dt.timedelta(days=1)
cnt=0
for k in sorted(R):
    rows=R[k]; one="1H" in k[0]; BE=1/1.9 if one else 1/1.85; line=55.63 if one else 57.05
    if len(rows)<20: continue
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; sd=statistics.pstdev(dm) or 1; z=(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm))); a=[w for d_,w in rows if d_<h]; b=[w for d_,w in rows if d_>=h]
    wr,wa,wb=100*sum(w for _,w in rows)/len(rows),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)); ok=min(wr,wa,wb)>=line and z>=3; cnt+=1
    print("%s | %s | %s | %.1f(%.1f / %.1f)本 %d 日 %d z %.2f%s"%(k[0],k[1],k[2],wr,wa,wb,len(rows),len(dm),z," ★合格" if ok else ""))
print("通り数",cnt)
