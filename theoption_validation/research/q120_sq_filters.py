"""Q120: SQ の日(第 2 金曜)の朝 09:00 JST に条件を掛ける。q118_cny_fix_sq.py のキャッシュを使う。
条件(実行前に固定、仕組みから選んだ 4 つ): (A) 前の米国の取引日の S&P500 が上げ / 下げ、(B) 直近 5 取引日の S&P500 が上げ / 下げ(SQ 週の株の向き)、
 (C) 3・6・9・12 月の SQ(先物も決済)/ それ以外、(D) ゴトー日 / それ以外。型: 09:00 建ての 15M と 1H、HIGH と LOW。4 通貨(USDJPY・EURJPY・GBPJPY・AUDJPY 合成)。
 合格 = 全体・前半・後半とも基準(15M 57.05 / 1H 55.63)以上、日単位 z 3.0 以上、かつ SQ 以外の金曜の同じ条件より高い(SQ に固有)。
使い方: python3 -I q120_sq_filters.py <q118 のキャッシュ> <gspc.json> <to_live.py のある場所>
"""
import sys,json,math,datetime as dt,collections,statistics
X=json.load(open(sys.argv[1])); r=json.load(open(sys.argv[2]))["chart"]["result"][0]; sys.path.insert(0,sys.argv[3]); import to_live as L
cl=[(str(dt.datetime.utcfromtimestamp(t).date()),c) for t,c in zip(r["timestamp"],r["indicators"]["quote"][0]["close"]) if c]; h="2021-12"
def spx(day,n):
    prev=[i for i,(dd,c) in enumerate(cl) if dd<day]
    if len(prev)<n+1: return None
    i=prev[-1]; return cl[i][1]>cl[i-n][1]
def at(p,t):
    if p=="AUDJPY":
        a,u=at("AUDUSD",t),at("USDJPY",t); return a*u if a and u else None
    for k in range(3):
        v=X[p].get((t+dt.timedelta(minutes=k)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
R=collections.defaultdict(list); d=dt.date(2016,12,2)
while d<=dt.date(2026,12,4):
    t0=dt.datetime(d.year,d.month,d.day); ds=str(d); sq="SQ" if 8<=d.day<=14 else "他の金曜"
    conds=[("条件なし",True),("前日の株 上げ" if spx(ds,1) else "前日の株 下げ",spx(ds,1) is not None),("5 日の株 上げ" if spx(ds,5) else "5 日の株 下げ",spx(ds,5) is not None),("ゴトー日" if L.is_gotobi(d) else "ゴトー日以外",True)]
    if sq=="SQ": conds.append(("3・6・9・12 月" if d.month%3==0 else "その他の月",True))
    for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY"):
        b=at(p,t0)
        for lab,mins in (("15M",15),("1H",60)):
            c=at(p,t0+dt.timedelta(minutes=mins))
            if b and c:
                b_,c_=round(b,3),round(c,3)
                for cn,ok in conds:
                    if ok: R[(lab,cn,sq,"HIGH")].append((ds,c_>b_)); R[(lab,cn,sq,"LOW")].append((ds,c_<b_))
    d+=dt.timedelta(days=7)
def st(rows,BE):
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; sd=statistics.pstdev(dm) or 1; a=[w for d_,w in rows if d_<h]; b=[w for d_,w in rows if d_>=h]
    return 100*sum(w for _,w in rows)/len(rows),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),len(dm),(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm)))
for lab,BE,line in (("15M",1/1.85,57.05),("1H",1/1.9,55.63)):
    print("== %s(基準 %.2f)| 条件 | 向き | SQ の日: 勝率(前半 / 後半)日数 z | 他の金曜: 勝率(前半 / 後半)日数"%(lab,line))
    for cn in ("条件なし","前日の株 上げ","前日の株 下げ","5 日の株 上げ","5 日の株 下げ","ゴトー日","ゴトー日以外","3・6・9・12 月","その他の月"):
        for sel in ("HIGH","LOW"):
            s=R.get((lab,cn,"SQ",sel)); o=R.get((lab,cn,"他の金曜",sel))
            if not s: continue
            a=st(s,BE); ok=min(a[:3])>=line and a[4]>=3
            print("  %s %s | %.1f(%.1f / %.1f)%d 日 z %.2f%s | %s"%(cn.ljust(10),sel,a[0],a[1],a[2],a[3],a[4]," ★" if ok else "","%.1f(%.1f / %.1f)%d 日"%st(o,BE)[:4] if o else "-"))
