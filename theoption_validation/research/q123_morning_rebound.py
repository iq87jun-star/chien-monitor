"""Q123: Q122 で惜しかった「SQ の日 09:00 建て 15M、直前 4 時間(05:00 → 09:00 JST)に下げた → HIGH」は SQ に固有か。全部の平日・曜日別・SQ 以外の金曜と比べる。
あわせて 1H(09:00 → 10:00)と、主因(円高 / ドル安)、ゴトー日かどうかも並べる。q122 のキャッシュを使う。基準: 15M 57.05 / 1H 55.63、日単位 z 3.0。
使い方: python3 -I q123_morning_rebound.py <q122 のキャッシュ> <to_live.py のある場所>
"""
import sys,json,math,datetime as dt,collections,statistics
X=json.load(open(sys.argv[1])); sys.path.insert(0,sys.argv[2]); import to_live as L; h="2021-12"; P=("USDJPY","EURJPY","GBPJPY","AUDUSD"); JP=("USDJPY","EURJPY","GBPJPY","AUDJPY")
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
R=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,12,4):
    if d.weekday()<5:
        t=dt.datetime(d.year,d.month,d.day); ds=str(d); wd="月火水木金"[d.weekday()]; sq=d.weekday()==4 and 8<=d.day<=14
        tags=["全部の平日",wd+"曜","ゴトー日" if L.is_gotobi(d) else "ゴトー日以外"]+(["SQ の日"] if sq else ["SQ 以外の全部"])+(["SQ 以外の金曜"] if d.weekday()==4 and not sq else [])
        dr=driver(t-dt.timedelta(hours=4),t)
        for p in JP:
            b,q4=at(p,t),at(p,t-dt.timedelta(hours=4))
            if not (b and q4): continue
            for lab,mins in (("15M",15),("1H",60)):
                c=at(p,t+dt.timedelta(minutes=mins))
                if not c: continue
                hi=round(c,3)>round(b,3)
                for tg in tags:
                    for pp in ((p,"4 通貨") if tg in ("全部の平日","SQ の日","SQ 以外の全部") else ("4 通貨",)):
                        R[(lab,tg,pp,"下げ → HIGH" if b<q4 else "下げていない日の HIGH")].append((ds,hi))
                if p=="USDJPY" and b<q4 and dr is not None: R[(lab,"全部の平日","USDJPY","下げ × 円高が主因 → HIGH" if dr else "下げ × ドル安が主因 → HIGH")].append((ds,hi))
    d+=dt.timedelta(days=1)
for k in sorted(R):
    rows=R[k]; one=k[0]=="1H"; BE=1/1.9 if one else 1/1.85; line=55.63 if one else 57.05; D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; sd=statistics.pstdev(dm) or 1; z=(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm))); a=[w for d_,w in rows if d_<h]; b=[w for d_,w in rows if d_>=h]; r12=[w for d_,w in rows if d_>="2025-12"]; yrs=collections.defaultdict(list)
    for d_,w in rows: yrs[d_[:4]].append(w)
    wr,wa,wb=100*sum(w for _,w in rows)/len(rows),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)); ok=min(wr,wa,wb)>=line and z>=3
    print("%s | %s | %s | %s | %.1f(%.1f / %.1f)本 %d 日 %d z %.2f 年 %d/10 直近 12 か月 %.1f%s"%(k[0],k[1],k[2],k[3],wr,wa,wb,len(rows),len(dm),z,sum(sum(v)/len(v)>BE for y,v in yrs.items() if "2017"<=y<="2026"),100*sum(r12)/max(1,len(r12))," ★合格" if ok else ""))
