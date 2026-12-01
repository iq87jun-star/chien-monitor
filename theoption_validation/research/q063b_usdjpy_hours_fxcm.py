"""Q063b: Q063 を FXCM の 1 分足の中値で確かめる(建て = 各時刻の :00 の始値、判定 = 20:59 UTC の終値 = 06:00 JST の直前)。USDJPY、火〜金の商品。
短い保有(05:00 建て → 06:00 判定)は判定値の取り方に敏感(P13)なので、スプレッドが開く 21:00 の始値ではなく 20:59 の終値で見る。
使い方: python3 -I q063b_usdjpy_hours_fxcm.py <FXCM の置き場> <キャッシュ.json>
"""
import sys,os,csv,gzip,glob,json,datetime as dt,math
F,C=sys.argv[1:3]; BE=1/1.95; h="2021-12"
if os.path.exists(C): M=json.load(open(C))
else:
    M={}
    for f in glob.glob(f"{F}/USDJPY_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(f,"rt")):
                t=r[0][11:16]
                if t[3:]=="00": M[r[0][:16]]=(float(r[1])+float(r[5]))/2
                elif t in ("20:59","20:58","20:57","20:56","20:55"): M[r[0][:16]]=(float(r[4])+float(r[8]))/2
        except Exception: pass
    json.dump(M,open(C,"w"))
def g(x): return M.get(x.strftime("%m/%d/%Y %H:%M"))
def jst(k): return "%02d:00"%((21-k+9)%24)
print("USDJPY(FXCM 中値)。直前 4 時間に下げ → HIGH。勝率(前半/後半) z n | 上げ → LOW")
d=dt.date(2016,12,1); R={}
while d<=dt.date(2026,11,27):
    if d.weekday()<4:
        x=dt.datetime(d.year,d.month,d.day,21); j=None
        for mm in (59,58,57,56,55):
            j=g(dt.datetime(d.year,d.month,d.day,20,mm))
            if j: break
        if j:
            for k in range(1,24):
                e=x-dt.timedelta(hours=k); p=g(e); q=g(e-dt.timedelta(hours=4))
                if p and q and p!=q and j!=p: R.setdefault((k,p<q),[]).append((str(d),(j>p) if p<q else (j<p)))
    d+=dt.timedelta(days=1)
def st(v):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]
    return 100*sum(w)/len(w),100*sum(a)/len(a),100*sum(b)/len(b),(sum(w)/len(w)-BE)/math.sqrt(BE*(1-BE)/len(w)),len(w)
for k in (23,22,14,9,8,7,6,5,4,3,2,1):
    print((jst(k)).ljust(6),"%.1f (%.1f/%.1f) z%.1f n%d"%st(R[(k,True)]),"|","%.1f (%.1f/%.1f) z%.1f"%st(R[(k,False)])[:4])
import collections
for k in (1,2,4):
    by=collections.defaultdict(list)
    for dd,w in R[(k,True)]: by[dd[:4]].append(w)
    print(jst(k),"年別:"," ".join("%s %.0f" %(y,100*sum(v)/len(v)) for y,v in sorted(by.items())))
