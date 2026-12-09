"""Q121: 人民元の基準値(10:15 JST)の直後 15M(10:15 → 10:30)に条件を掛ける。q118 のキャッシュを使う。人民元そのものの分足は配信元に無い(USDCNH は 404)ので、豪ドルと円で代用。
条件(実行前に固定): (A) 直前 15 分の値幅が大きい日(その通貨の直前 250 日の上位 20%)に逆 / 同じ向き、(B) 前の米国の取引日の S&P500 が上げ / 下げ × HIGH / LOW、
 (C) 月曜(週末をはさんだ最初の基準値)/ 火〜金 × 逆 / 同じ向き / HIGH / LOW、(D) 直前 15 分に AUDUSD と USDJPY が逆向き(= 豪ドル円が大きく動いた)の日に AUDJPY を逆 / 同じ向き。
 通貨 AUDUSD・AUDJPY(合成)・USDJPY。合格 = 全体・前半・後半とも 57.05% 以上、日単位 z 3.0 以上。
使い方: python3 -I q121_cny_filters.py <q118 のキャッシュ> <gspc.json>
"""
import sys,json,math,datetime as dt,collections,statistics
X=json.load(open(sys.argv[1])); r=json.load(open(sys.argv[2]))["chart"]["result"][0]; BE=1/1.85; h="2021-12"
cl=[(str(dt.datetime.fromtimestamp(t,dt.timezone.utc).date()),c) for t,c in zip(r["timestamp"],r["indicators"]["quote"][0]["close"]) if c]
def spx(day):
    prev=[i for i,(dd,c) in enumerate(cl) if dd<day]
    return None if len(prev)<2 else cl[prev[-1]][1]>cl[prev[-1]-1][1]
def at(p,t):
    if p=="AUDJPY":
        a,u=at("AUDUSD",t),at("USDJPY",t); return a*u if a and u else None
    for k in range(3):
        v=X[p].get((t+dt.timedelta(minutes=k)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
R=collections.defaultdict(list); hist=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,12,4):
    if d.weekday()<5:
        t0=dt.datetime(d.year,d.month,d.day,1); ds=str(d); s=spx(ds); mon="月曜" if d.weekday()==0 else "火〜金"; mv={}
        for p in ("AUDUSD","AUDJPY","USDJPY"):
            q,b,c=at(p,t0),at(p,t0+dt.timedelta(minutes=15)),at(p,t0+dt.timedelta(minutes=30)); dig=3 if p.endswith("JPY") else 5
            if not (q and b and c): continue
            q_,b_,c_=round(q,dig),round(b,dig),round(c,dig); hi,lo=c_>b_,c_<b_; up=b_>q_; dn=b_<q_; mv[p]=(up,dn,hi,lo)
            rev=(lo if up else hi) if (up or dn) else None; same=(hi if up else lo) if (up or dn) else None
            size=abs(b/q-1); H=hist[p][-250:]; big=len(H)>=100 and size>=sorted(H)[int(len(H)*0.8)]; hist[p].append(size)
            for pp in (p,"3 通貨"):
                if rev is not None:
                    R[("(A) 値幅が大きい日" if big else "(A) それ以外の日",pp,"逆")].append((ds,rev)); R[("(A) 値幅が大きい日" if big else "(A) それ以外の日",pp,"同じ向き")].append((ds,same))
                    R[("(C) "+mon,pp,"逆")].append((ds,rev)); R[("(C) "+mon,pp,"同じ向き")].append((ds,same))
                if s is not None: R[("(B) 前日の株 上げ" if s else "(B) 前日の株 下げ",pp,"HIGH")].append((ds,hi)); R[("(B) 前日の株 上げ" if s else "(B) 前日の株 下げ",pp,"LOW")].append((ds,lo))
                R[("(C) "+mon,pp,"HIGH")].append((ds,hi)); R[("(C) "+mon,pp,"LOW")].append((ds,lo))
        if "AUDUSD" in mv and "USDJPY" in mv and "AUDJPY" in mv:
            a,u,j=mv["AUDUSD"],mv["USDJPY"],mv["AUDJPY"]
            for nm,cond,up in (("(D) 豪ドル高 + 円安",a[0] and u[0],True),("(D) 豪ドル安 + 円高",a[1] and u[1],False)):
                if cond: R[(nm,"AUDJPY","逆")].append((ds,j[3] if up else j[2])); R[(nm,"AUDJPY","同じ向き")].append((ds,j[2] if up else j[3]))
    d+=dt.timedelta(days=1)
best=[]
for k in sorted(R):
    rows=R[k]; D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; sd=statistics.pstdev(dm) or 1; z=(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm))); a=[w for d_,w in rows if d_<h]; b=[w for d_,w in rows if d_>=h]
    wr,wa,wb=100*sum(w for _,w in rows)/len(rows),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)); ok=min(wr,wa,wb)>=57.05 and z>=3; best.append((wr,k))
    print("%s | %s | %s | %.1f(%.1f / %.1f)本 %d 日 %d z %.2f%s"%(k[0],k[1],k[2],wr,wa,wb,len(rows),len(dm),z," ★合格" if ok else ""))
print("通り数 %d、最高 %.1f%% %s"%(len(best),max(best)[0],max(best)[1]))
