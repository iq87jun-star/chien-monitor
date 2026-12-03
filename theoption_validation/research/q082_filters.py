"""Q082: 惜しい 2 候補にフィルター。(A) USDCHF 05:00 下げ→HIGH × 主因 / USDJPY と重ならない日。(B) EURAUD 08:00 上げ→LOW × 主因 / 上げ幅。FXCM の中値。
使い方: python3 -I q082_filters.py <q081 キャッシュ> <q067 キャッシュ> <q039 キャッシュ>
"""
import sys,json,math,datetime as dt,collections,statistics
X=json.load(open(sys.argv[1])); H=json.load(open(sys.argv[2])); RAW=json.load(open(sys.argv[3])); BE=1/1.95; h="2021-12"
def st(v,lab):
    if len(v)<30: print("   ",lab,"本数不足",len(v)); return None
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; n=len(w); r12=[x[1] for x in v if x[0]>="2025-12"]; yrs=collections.defaultdict(list)
    for r_ in v: yrs[r_[0][:4]].append(r_[1])
    s=dict(wr=100*sum(w)/n,a=100*sum(a)/max(1,len(a)),b=100*sum(b)/max(1,len(b)),z=(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n),n=n,yr=sum(sum(y)/len(y)>BE for k,y in yrs.items() if "2017"<=k<="2026"),r12=100*sum(r12)/max(1,len(r12)))
    print("    %s %.1f%%(前半 %.1f / 後半 %.1f)z %.1f n %d 年 %d/10 直近 12 か月 %.1f"%(lab.ljust(22),s["wr"],s["a"],s["b"],s["z"],s["n"],s["yr"],s["r12"])); return s
def pair(name,rows,col,la,lb):
    print("  ",name); A=st([r for r in rows if r[col] is True],la); B=st([r for r in rows if r[col] is False],lb)
print("== (A) USDCHF 05:00 下げ→HIGH")
rows=[]; d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<4:
        ds=d.strftime("%m/%d/%Y")
        def g(p,t): return X[p].get(ds+" "+t)
        def jd(p): return next((X[p][ds+" 20:%02d"%m] for m in (59,58,57,56,55) if ds+" 20:%02d"%m in X[p]),None)
        a,b,j=g("USDCHF","20:00"),g("USDCHF","16:00"),jd("USDCHF")
        if a and b and j and a<b and j!=a:
            e1,e0=g("EURUSD","20:00"),g("EURUSD","16:00"); u1,u0=g("USDJPY","20:00"),g("USDJPY","16:00")
            rows.append((str(d),j>a,(e1>e0) if e1 and e0 else None,(not u1<u0) if u1 and u0 else None))
    d+=dt.timedelta(days=1)
st(rows,"全部")
pair("(a1) 主因",rows,2,"ドル安が主因","スイス高が主因")
pair("(a2) USDJPY との重なり",rows,3,"USDJPY は下げていない","USDJPY も下げた")
print("== (B) EURAUD 08:00 上げ→LOW(建て 23:00 UTC、基準 19:00 UTC、判定は翌日 20:55〜20:59 の最後の値)")
def hx(p,t): return H[p].get(t.strftime("%m/%d/%Y %H:%M"))
def ea(t):
    e,a,u=hx("EURJPY",t),hx("AUDUSD",t),hx("USDJPY",t); return e/(a*u) if e and a and u else None
def last(p,d_):
    ds=d_.strftime("%m/%d/%Y"); return next((RAW[p][ds+" 20:%02d"%m] for m in (59,58,57,56,55) if ds+" 20:%02d"%m in RAW[p]),None)
rows=[]; hist=[]; d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<4:
        t1=dt.datetime(d.year,d.month,d.day,21)-dt.timedelta(hours=22); t0=t1-dt.timedelta(hours=4)
        p,q=ea(t1),ea(t0); je,ja,ju=last("EURJPY",d),last("AUDUSD",d),last("USDJPY",d)
        if p and q and je and ja and ju and p>q:
            j=je/(ja*ju)
            if j!=p:
                a1,a0=hx("AUDUSD",t1),hx("AUDUSD",t0); sz=math.log(p/q); big=None if len(hist)<50 else sz>statistics.median(hist[-250:]); hist.append(sz)
                rows.append((str(d),j<p,a1<a0,big))
    d+=dt.timedelta(days=1)
st(rows,"全部")
pair("(b1) 主因",rows,2,"豪ドル安が主因","ユーロ高が主因")
pair("(b2) 上げ幅",rows,3,"上げ幅が大","上げ幅が小")
# (B)(b1) を v1.33 の形に足した場合(引数 4 以降 = q076_fine_reweight.py と同じ 7 つ)
if len(sys.argv)>4:
    import os
    EA=[r for r in rows if r[2] is True and r[0]<="2026-08-28"]
    src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"q076_fine_reweight.py"),encoding="utf-8").read(); sys.argv=[sys.argv[0]]+sys.argv[4:]
    g={}; exec(src[:src.index("days=sorted(")],g); C=g["C"]; C["EURAUD"]=collections.defaultdict(float)
    for dd,w,_,_ in EA: C["EURAUD"][dd]+=10000*(0.95 if w else -1)   # 建ては判定日(UTC)の JST 08:00 = 同じ日付
    G=list(C); days=sorted(set(d_ for x in G for d_ in C[x] if "2016-12"<=d_<"2026-09")); V={x:[C[x].get(d_,0.0) for d_ in days] for x in G}
    def stat(wt,lo="0",hi="9"):
        cum=pk=dd=0.0; mon=collections.defaultdict(float)
        for n,d_ in enumerate(days):
            if not lo<=d_<hi: continue
            x=sum(w*V[k][n] for k,w in wt.items() if w); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[d_[:7]]+=x
        return cum/len(mon),dd,min(mon.values()),mon
    BASE={"月曜":0.75,"EURGBP":1,"AUDJPY02":1,"仲値":1.25,"UJ00":1,"UJ02":1,"UJ05":1,"月末3":1,"USDCHF":1}
    b=stat(BASE); DD0=b[1]*2.02
    for stake in (0.5,1.0,2.0):
        wt=dict(BASE); wt["EURAUD"]=stake; t=stat(wt); sc=DD0/t[1]; a=stat(wt,"0",h); c=stat(wt,h,"9"); a0=stat(BASE,"0",h); c0=stat(BASE,h,"9")
        print("  + EURAUD 08:00 LOW(豪ドル安が主因)基準額 %d: ×2.02 のまま 月 %d DD %d 最悪月 %d | DD を揃えた月平均 %d(%+.1f%%)| 効率 前半 %.3f→%.3f 後半 %.3f→%.3f"%(10000*stake,t[0]*2.02,t[1]*2.02,t[2]*2.02,t[0]*sc,100*(t[0]/t[1]/(b[0]/b[1])-1),a0[0]/a0[1],a[0]/a[1],c0[0]/c0[1],c[0]/c[1]))
    m0=b[3]; me={k:0.0 for k in m0}
    for dd,w,_,_ in EA:
        if dd[:7] in me: me[dd[:7]]+=10000*(0.95 if w else -1)
    ks=sorted(m0); xa=[m0[k] for k in ks]; ya=[me[k] for k in ks]; mx=sum(xa)/len(xa); my=sum(ya)/len(ya)
    print("  既存の脚(v1.33)との月次相関 %.2f、本数 月 %.1f 本"%(sum((x-mx)*(y-my) for x,y in zip(xa,ya))/math.sqrt(sum((x-mx)**2 for x in xa)*sum((y-my)**2 for y in ya)),len(EA)/len(ks)))
