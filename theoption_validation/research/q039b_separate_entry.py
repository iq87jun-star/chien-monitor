"""Q039b: Q039 の頑健性。条件(06:00 → 07:00 に下げ)は 22:00 UTC の最初の足で判定し、建ては別の値(22:05 UTC の始値)にする。
条件と建値が同じ値だと、その値の雑音だけで見かけの「戻り」が出るため(共有する値の偏り)。円クロス 6 通貨。
使い方: python3 -I q039b_separate_entry.py <q039 のキャッシュ.json>
"""
import sys,json,datetime as dt,math,collections,statistics
RAW=json.load(open(sys.argv[1])); BE=100/1.95; h="2021-11-01"
def pts(b):
    R={};E={};E5={}
    for ts,v in RAW[b].items():
        d=ts[6:10]+"-"+ts[:2]+"-"+ts[3:5]; mm=ts[11:16]
        if mm[:2]=="20":
            if d not in R or mm>R[d][0]: R[d]=(mm,v)
        else:
            if d not in E or mm<E[d][0]: E[d]=(mm,v)
            if mm=="22:05": E5[d]=v
    return {d:v for d,(m,v) in R.items() if m>="20:55"},{d:v for d,(m,v) in E.items() if m<="22:01"},E5
P={b:pts(b) for b in RAW}
def syn(a,b,op): return tuple({d:(A[d]*B[d] if op=="*" else A[d]/B[d]) for d in A if d in B} for A,B in zip(P[a],P[b]))
P["AUDJPY"]=syn("AUDUSD","USDJPY","*"); P["CHFJPY"]=syn("USDJPY","USDCHF","/"); P["CADJPY"]=syn("USDJPY","USDCAD","/")
JPY=("USDJPY","EURJPY","GBPJPY","AUDJPY","CHFJPY","CADJPY")
for lab,same in (("建て = 条件と同じ 22:00 の値",True),("建て = 22:05 の値(条件は 22:00)",False)):
    print("==",lab)
    for wd in range(1,5):
        by=collections.defaultdict(list); pip=[]
        for p in JPY:
            R,E,E5=P[p]
            for d,e0 in E.items():
                D=dt.date.fromisoformat(d); nx=D+dt.timedelta(days=1)
                if nx.weekday()!=wd: continue
                j=R.get(str(nx)); r=R.get(d); e=e0 if same else E5.get(d)
                if None in (j,r,e) or not e0<r or j==e: continue
                by[str(nx)].append(j>e); pip.append((e-e0)*100)
        w=[x for v in by.values() for x in v]; a=[x for d,v in by.items() if d<h for x in v]; b=[x for d,v in by.items() if d>=h for x in v]
        x=[100*sum(v)/len(v) for v in by.values()]; se=statistics.stdev(x)/len(x)**.5
        print("火水木金"[wd-1],"勝率 %.1f(前半 %.1f / 後半 %.1f) n%d | 日数 %d 日平均 %.1f t %.2f | 5 分での戻り 平均 %.2f pip"%(100*sum(w)/len(w),100*sum(a)/len(a),100*sum(b)/len(b),len(w),len(x),statistics.mean(x),(statistics.mean(x)-BE)/se,statistics.mean(pip)))
