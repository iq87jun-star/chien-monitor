"""Q079: 金(XAUUSD)23H(1.95 倍、判定 06:00 JST = 21:00 UTC)。建て = 判定の k 時間前、条件 = 建ての前 4 時間に下げた → HIGH / 上げた → LOW。火〜金の商品。
Dukascopy 時間足の中値(プロップ枝、2021-01〜2025-12)。一次見積もり(5 年)。使い方: python3 -I q079_gold_ny.py <bid> <ask> [<USDJPY bid> <USDJPY ask>]
"""
import sys,csv,gzip,math,datetime as dt,collections
def rd(f,col="open"): return {dt.datetime.strptime(r["timestamp"][:19],"%Y-%m-%d %H:%M:%S"):float(r[col]) for r in csv.DictReader(gzip.open(f,"rt")) if r["high"]!=r["low"]}
CL={}
def mid(b,a):
    B=rd(b); A=rd(a); m={k:(B[k]+A[k])/2 for k in B if k in A}; Bc=rd(b,"close"); Ac=rd(a,"close"); CL[id(m)]={k:(Bc[k]+Ac[k])/2 for k in Bc if k in Ac}; return m
M=mid(sys.argv[1],sys.argv[2]); BE=1/1.95; h="2021-12"
def scan(M,ks=range(1,13)):
    res=collections.defaultdict(list); d=dt.date(2016,12,1)
    while d<=dt.date(2026,8,28):
        if d.weekday()<4:
            x=dt.datetime(d.year,d.month,d.day,21); j=CL[id(M)].get(x-dt.timedelta(hours=1))   # 判定 = 20:00 UTC の足の終値(金は夏時間に 21:00 UTC で休場に入るため)
            if j:
                for k in ks:
                    e=x-dt.timedelta(hours=k); p=M.get(e); q=M.get(e-dt.timedelta(hours=4))
                    if p and q and p!=q and j!=p: res[(k,"下げ→HIGH" if p<q else "上げ→LOW")].append((str(d),(j>p) if p<q else (j<p)))
        d+=dt.timedelta(days=1)
    return res
def st(v):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; n=len(w); yrs=collections.defaultdict(list)
    for dd,x in v: yrs[dd[:4]].append(x)
    return 100*sum(w)/n,100*sum(a)/len(a),100*sum(b)/len(b),(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n),n,sum(sum(y)/len(y)>BE for k_,y in yrs.items() if "2017"<=k_<="2026")
R=scan(M)
print("金 23H。勝率(前半/後半) z n 損益分岐超の年(10 年中)。損益分岐 51.28 / 合格線 54.28")
for k in range(12,0,-1):
    print("建て %02d:00 JST"%((21-k+9)%24)," | ".join("%s %.1f(%.1f/%.1f) z%.1f n%d %d/10"%((dname,)+st(R[(k,dname)])) for dname in ("下げ→HIGH","上げ→LOW")))
# 条件なしの HIGH(金の上昇の分)を引いて見る
for k in (1,2,4,6):
    al=[(dd,w) for dd,w in R[(k,"下げ→HIGH")]]+[(dd,not w) for dd,w in R[(k,"上げ→LOW")]]; print("  参考: 建て %02d:00 条件なし HIGH %.1f%%(%d)"%((21-k+9)%24,100*sum(w for dd,w in al)/len(al),len(al)))
if len(sys.argv)>4:
    U=scan(mid(sys.argv[3],sys.argv[4]),ks=(1,4,6))
    for k in (1,4,6):
        g=dict(R[(k,"下げ→HIGH")]); u=dict(U[(k,"下げ→HIGH")]); both=[x for x in g if x in u]
        print("  USDJPY %02d:00 との同じ日: 両方発注 %d 日(金の %.0f%%)、勝ち負けの一致 %.0f%%"%((21-k+9)%24,len(both),100*len(both)/len(g),100*sum(g[x]==u[x] for x in both)/max(1,len(both))))
