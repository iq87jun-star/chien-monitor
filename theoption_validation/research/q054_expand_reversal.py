"""Q054: 「直前に下げた後の戻り」を未使用の通貨へ(USDJPY 02:00 と同じ探し方)。ユーザー「他に確度の高い改良案はありますか」。
(A) NY 午後の戻り: 17:00 UTC(02:00 JST)建て → 20:59 UTC 判定。13→17 UTC に下げた日は HIGH / 上げた日は LOW。ドルストレート 5 通貨と EURGBP(火〜金)。
(B) 月曜 07:00 HIGH を未使用の円クロス(USDJPY・GBPJPY・CHFJPY・CADJPY)で。金曜に自身が下げた週だけ / 全週。
事前登録: 条件つきの勝率が全体・前半・後半とも合格線 54.28% 超、損益分岐に対する z 3.0 以上((B) は日単位)、かつ現行(+ USDJPY 02:00)に基準額 5,000 を足して DD を揃えた月平均が 3% 以上増える。
使い方: python3 -I q054_expand_reversal.py <q039 キャッシュ> <q049 キャッシュ>
"""
import sys,os,json,math,datetime as dt,collections
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
RAW=json.load(open(sys.argv[1])); H=json.load(open(sys.argv[2])); BE=1/1.95; h="2021-12"
def split(b):
    R={};E={}
    for ts,v in RAW[b].items():
        d=ts[6:10]+"-"+ts[:2]+"-"+ts[3:5]; mm=ts[11:16]
        if mm[:2]=="20":
            if mm>="20:55" and (d not in R or mm>R[d][0]): R[d]=(mm,v)
        elif d not in E or mm<E[d][0]: E[d]=(mm,v)
    return {d:v for d,(m,v) in R.items()},{d:v for d,(m,v) in E.items()}
P={b:split(b) for b in RAW}
def hh(b,k,t): return H[b].get(k+" "+t) if b in H else None
SYN={"EURGBP":("EURUSD","GBPUSD","/"),"CHFJPY":("USDJPY","USDCHF","/"),"CADJPY":("USDJPY","USDCAD","/"),"AUDJPY":("AUDUSD","USDJPY","*")}
def comb(a,b,op): return None if a is None or b is None else (a*b if op=="*" else a/b)
def close(p,d): return comb(P[SYN[p][0]][0].get(d),P[SYN[p][1]][0].get(d),SYN[p][2]) if p in SYN else P[p][0].get(d)
def opn(p,d): return comb(P[SYN[p][0]][1].get(d),P[SYN[p][1]][1].get(d),SYN[p][2]) if p in SYN else P[p][1].get(d)
def hour(p,k,t): return comb(hh(SYN[p][0],k,t),hh(SYN[p][1],k,t),SYN[p][2]) if p in SYN else hh(p,k,t)
def st(w):
    if len(w)<30: return "-(%d)"%len(w)
    z=(sum(w)/len(w)-BE)/math.sqrt(BE*(1-BE)/len(w)); return "%.1f(%d) z%.1f"%(100*sum(w)/len(w),len(w),z)
rows,me=pf.load()
def uj_series():
    ex={}; d=dt.date(2016,12,1)
    while d<=dt.date(2026,11,27):
        if d.weekday()<4:
            k=d.strftime("%m/%d/%Y"); a=hour("USDJPY",k,"13:00"); b=hour("USDJPY",k,"17:00"); c=close("USDJPY",str(d))
            if a and b and c and b<a: ex[str(d+dt.timedelta(days=1))]=5000*0.95 if c>b else -5000
        d+=dt.timedelta(days=1)
    return ex
UJ=uj_series(); base=pf.stats(pf.series(rows,me,sizing=True,extra=UJ)); B=base["最大DD"]; print("基準(現行 + USDJPY 02:00): 月 %d DD %d"%(base["月平均"],B))
def add(ex):
    e=dict(UJ)
    for k,v in ex.items(): e[k]=e.get(k,0)+v
    s=pf.stats(pf.series(rows,me,sizing=True,extra=e)); return "足すと DD を揃えた月平均 %+.1f%%"%(100*(s["月平均"]*B/s["最大DD"]/base["月平均"]-1))
print("\n== (A) NY 午後の戻り(02:00 JST 建て、火〜金)")
for p in ("EURUSD","GBPUSD","AUDUSD","USDCHF","USDCAD","EURGBP"):
    T=[]; d=dt.date(2016,12,1)
    while d<=dt.date(2026,11,27):
        if d.weekday()<4:
            k=d.strftime("%m/%d/%Y"); a=hour(p,k,"13:00"); b=hour(p,k,"17:00"); c=close(p,str(d))
            if a and b and c and a!=b and c!=b: T.append((str(d),b<a,c>b))
        d+=dt.timedelta(days=1)
    dn=[t for t in T if t[1]]; up=[t for t in T if not t[1]]
    exd={str(dt.date.fromisoformat(t[0])+dt.timedelta(days=1)):(5000*0.95 if t[2] else -5000) for t in dn}
    exu={str(dt.date.fromisoformat(t[0])+dt.timedelta(days=1)):(5000*0.95 if not t[2] else -5000) for t in up}
    print(p,"下げ→HIGH",st([t[2] for t in dn]),"(前半",st([t[2] for t in dn if t[0]<h]).split(" z")[0],"後半",st([t[2] for t in dn if t[0]>=h]).split(" z")[0],")",add(exd),"| 上げ→LOW",st([not t[2] for t in up]),"(",st([not t[2] for t in up if t[0]<h]).split(" z")[0],"/",st([not t[2] for t in up if t[0]>=h]).split(" z")[0],")",add(exu))
print("\n== (B) 月曜 07:00 HIGH(未使用の円クロス)")
for p in ("USDJPY","GBPJPY","CHFJPY","CADJPY","EURJPY","AUDJPY"):
    T=[]; d=dt.date(2016,12,4)   # 日曜(UTC)
    while d<=dt.date(2026,11,22):
        fri=d-dt.timedelta(days=2); thu=fri-dt.timedelta(days=1); mon=d+dt.timedelta(days=1)
        e=opn(p,str(d)); j=close(p,str(mon)); f1=close(p,str(fri)); f0=close(p,str(thu))
        if e and j and f1 and f0 and e!=j: T.append((str(mon),f1<f0,j>e))
        d+=dt.timedelta(days=7)
    dn=[t for t in T if t[1]]
    exd={t[0]:(5000*0.95 if t[2] else -5000) for t in dn}; exa={t[0]:(5000*0.95 if t[2] else -5000) for t in T}
    print(p,"全週",st([t[2] for t in T]),"| 金曜下落の週",st([t[2] for t in dn]),"(前半",st([t[2] for t in dn if t[0]<h]).split(" z")[0],"後半",st([t[2] for t in dn if t[0]>=h]).split(" z")[0],")",add(exd) if p not in ("EURJPY","AUDJPY") else "(現行の脚・参考)","| 上昇の週",st([t[2] for t in T if not t[1]]))
