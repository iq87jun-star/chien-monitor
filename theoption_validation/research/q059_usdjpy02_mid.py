"""Q059: USDJPY 02:00 HIGH(13→17 UTC に下げた日だけ)を Dukascopy の時間足で、bid / ask / 中値それぞれで計算。建て 17:00 UTC の始値、判定 21:00 UTC の始値。火〜金(UTC 月〜木)。
使い方: python3 -I q059_usdjpy02_mid.py <bid の時間足.csv.gz> <ask の時間足.csv.gz>
"""
import sys,os,csv,gzip,datetime as dt,collections,math
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
def rd(f): return {dt.datetime.strptime(r["timestamp"][:19],"%Y-%m-%d %H:%M:%S"):float(r["open"]) for r in csv.DictReader(gzip.open(f,"rt")) if float(r["volume"])>0 and r["timestamp"][11:13] in ("13","17","20","21")}
B=rd(sys.argv[1]); A=rd(sys.argv[2]); M={k:(B[k]+A[k])/2 for k in B if k in A}
def wr(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-"
BE=1/1.95; h="2021-12"
for name,px in (("bid",B),("ask",A),("中値",M)):
    T=[]; d=dt.date(2016,12,1)
    while d<=dt.date(2026,8,28):
        if d.weekday()<4:
            a,b,c=(px.get(dt.datetime(d.year,d.month,d.day,hh)) for hh in (13,17,21))
            if a and b and c and c!=b and a!=b: T.append((str(d),b<a,c>b))
        d+=dt.timedelta(days=1)
    dn=[t for t in T if t[1]]; w=[t[2] for t in dn]; z=(sum(w)/len(w)-BE)/math.sqrt(BE*(1-BE)/len(w))
    print(name.ljust(4),"下げた日",wr(w),"前半",wr([t[2] for t in dn if t[0]<h]),"後半",wr([t[2] for t in dn if t[0]>=h]),"z %.2f"%z,"| 下げていない日",wr([t[2] for t in T if not t[1]]))
    if name=="中値":
        by=collections.defaultdict(list)
        for t in dn: by[t[0][:4]].append(t[2])
        print("  年別:"," ".join("%s %.0f%%(%d)"%(y,100*sum(v)/len(v),len(v)) for y,v in sorted(by.items())))
        sp=[(M.get(dt.datetime(int(t[0][:4]),int(t[0][5:7]),int(t[0][8:]),21)),A.get(dt.datetime(int(t[0][:4]),int(t[0][5:7]),int(t[0][8:]),21)),B.get(dt.datetime(int(t[0][:4]),int(t[0][5:7]),int(t[0][8:]),21))) for t in dn]
        print("  21:00 の始値のスプレッド(ask − bid)の平均 %.1f pip / 17:00 %.1f pip"%(100*sum(a-b for m,a,b in sp)/len(sp),100*sum(A[k]-B[k] for k in M if k.hour==17)/sum(1 for k in M if k.hour==17)))
        rows,me=pf.load(); cur=pf.stats(pf.series(rows,me,sizing=True,),1,"2016-12","2026-09")
        ex={str(dt.date.fromisoformat(t[0])+dt.timedelta(days=1)):(5000*0.95 if t[2] else -5000) for t in dn}
        new=pf.stats(pf.series(rows,me,sizing=True,extra=ex),1,"2016-12","2026-09")
        print("  現行(〜2026-08): 月 %d DD %d | + USDJPY 02:00(中値): 月 %d DD %d 最悪月 %d → DD を揃えた月平均 %+.1f%%"%(cur["月平均"],cur["最大DD"],new["月平均"],new["最大DD"],new["最悪月"],100*(new["月平均"]*cur["最大DD"]/new["最大DD"]/cur["月平均"]-1)))
