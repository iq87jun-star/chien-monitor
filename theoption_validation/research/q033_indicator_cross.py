"""Q033: 既存の夜間の脚 × 日足のテクニカル指標 6 種(RSI は Q031 済み)。指標は建てる前の最後の NY 終値(21:00 UTC)までの日足で計算。
事前登録(結果を見る前に固定): 指標と帯
  BB   = ボリンジャー %B(20, 2σ): 0.2 未満 / 0.2〜0.8 / 0.8 以上
  SMA20= 終値の 20 日線からの位置: 下 / 上        SMA200 = 200 日線: 下 / 上
  MACD = MACD(12,26,9) のヒストグラム: 負 / 正     STO = ストキャスティクス %K(14): 20 未満 / 20〜80 / 80 以上
  ADX  = ADX(14): 20 未満 / 20〜30 / 30 以上
基準: 両端の帯の差 5pt 以上、z 3.0 以上(18 通りの同時検定。月曜 3 本は同じ日の連動を見て z を 1.41 で割る)、前半 / 後半で同じ向き。
使い方: python3 -I q033_indicator_cross.py <時間足の置き場>
"""
import sys,os,csv,gzip,json,datetime as dt,bisect,math,statistics
H=sys.argv[1]; D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data")
PAIR={"EURJPY_N6":"EURJPY","AUDJPY_N6":"AUDJPY","NZDJPY_N6":"NZDJPY","EURGBP_N6L":"EURGBP","AUDJPY_02":"AUDJPY"}
ENT={"EURJPY_N6":-2,"AUDJPY_N6":-2,"NZDJPY_N6":-2,"EURGBP_N6L":14,"AUDJPY_02":-7}
def daily(p):
    bars={}
    for r in csv.DictReader(gzip.open(f"{H}/{p}.csv.gz","rt")):
        if float(r["volume"])<=0: continue
        k=dt.datetime.strptime(r["timestamp"],"%Y-%m-%d %H:%M:%S"); end=(k+dt.timedelta(hours=3)).replace(hour=21,minute=0)  # 21:00 UTC 締め
        if k.hour>=21: end=(k+dt.timedelta(days=1)).replace(hour=21)
        else: end=k.replace(hour=21)
        o,h,l,c=map(float,(r["open"],r["high"],r["low"],r["close"])); b=bars.get(end)
        if b is None: bars[end]=[o,h,l,c]
        else: b[1]=max(b[1],h); b[2]=min(b[2],l); b[3]=c
    ks=sorted(k for k in bars if k.weekday()<5); return ks,[bars[k] for k in ks]
def ema(x,n):
    out=[];e=None;a=2/(n+1)
    for v in x: e=v if e is None else e+a*(v-e); out.append(e)
    return out
def indicators(bs):
    c=[b[3] for b in bs]; n=len(c); out=[{} for _ in range(n)]
    m12,m26=ema(c,12),ema(c,26); macd=[a-b for a,b in zip(m12,m26)]; sig=ema(macd,9)
    tr=[0];pdm=[0];ndm=[0]
    for i in range(1,n):
        h,l,pc=bs[i][1],bs[i][2],c[i-1]; tr.append(max(h-l,abs(h-pc),abs(l-pc)))
        up=h-bs[i-1][1]; dn=bs[i-1][2]-l; pdm.append(up if up>dn and up>0 else 0); ndm.append(dn if dn>up and dn>0 else 0)
    def wil(x):
        o=[None]*n; s=sum(x[1:15]); o[14]=s
        for i in range(15,n): s=s-s/14+x[i]; o[i]=s
        return o
    if n>30:
        T,P,N=wil(tr),wil(pdm),wil(ndm); dx=[None]*n
        for i in range(14,n):
            if T[i]: pdi,ndi=100*P[i]/T[i],100*N[i]/T[i]; dx[i]=100*abs(pdi-ndi)/(pdi+ndi) if pdi+ndi else 0
        adx=[None]*n; a=None
        for i in range(14,n):
            if i==27: a=sum(dx[14:28])/14; adx[i]=a
            elif i>27: a=(a*13+dx[i])/14; adx[i]=a
    for i in range(n):
        o=out[i]
        if i>=19:
            w=c[i-19:i+1]; m=sum(w)/20; sd=statistics.pstdev(w); o["SMA20"]=0 if c[i]<m else 1
            if sd>0: pb=(c[i]-(m-2*sd))/(4*sd); o["BB"]=0 if pb<0.2 else 1 if pb<0.8 else 2
        if i>=199: o["SMA200"]=0 if c[i]<sum(c[i-199:i+1])/200 else 1
        if i>=35: o["MACD"]=0 if macd[i]-sig[i]<0 else 1
        if i>=13:
            hh=max(b[1] for b in bs[i-13:i+1]); ll=min(b[2] for b in bs[i-13:i+1])
            if hh>ll: k=100*(c[i]-ll)/(hh-ll); o["STO"]=0 if k<20 else 1 if k<80 else 2
        if n>30 and adx[i] is not None: o["ADX"]=0 if adx[i]<20 else 1 if adx[i]<30 else 2
    return out
SER={}
for p in set(PAIR.values()): ks,bs=daily(p); SER[p]=(ks,indicators(bs))
rows=[]
for i,d,w,st,po,c in json.load(open(f"{D}/trades_night_10y.json")):
    e=dt.datetime.fromisoformat(d)+dt.timedelta(hours=ENT[i]); ks,iv=SER[PAIR[i]]; k=bisect.bisect_right(ks,e)-1
    if k<0 or (e-ks[k]).days>4: continue
    rows.append((i,d,w,c,iv[k]))
def z(a,b):
    if len(a)<20 or len(b)<20: return 0
    p=(sum(a)+sum(b))/(len(a)+len(b)); se=math.sqrt(p*(1-p)*(1/len(a)+1/len(b))); return (sum(a)/len(a)-sum(b)/len(b))/se
def f(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-(0)"
LAB={"BB":("%B<0.2","0.2-0.8",">=0.8"),"SMA20":("20日線の下","上"),"SMA200":("200日線の下","上"),"MACD":("MACD 負","正"),"STO":("%K<20","20-80",">=80"),"ADX":("ADX<20","20-30",">=30")}
groups=[("月曜 3 本(HIGH)",("EURJPY_N6","AUDJPY_N6","NZDJPY_N6"),1.41),("AUDJPY 02:00(HIGH)",("AUDJPY_02",),1.0),("EURGBP 23:00(LOW)",("EURGBP_N6L",),1.0)]
for name,ids,adj in groups:
    rs=sorted([r for r in rows if r[0] in ids],key=lambda r:r[1]); h=rs[len(rs)//2][1]
    print("\n==",name,"n",len(rs),"全体 %.1f"%(100*sum(r[2] for r in rs)/len(rs)))
    for ind,labs in LAB.items():
        nb=len(labs); line=[ind.ljust(6)]
        def bands(sub): return [[r[2] for r in sub if r[4].get(ind)==k] for k in range(nb)]
        A=bands(rs); B1=bands([r for r in rs if r[1]<h]); B2=bands([r for r in rs if r[1]>=h])
        zz=z(A[0],A[-1])/adj; d1=(sum(B1[0])/max(1,len(B1[0]))-sum(B1[-1])/max(1,len(B1[-1]))); d2=(sum(B2[0])/max(1,len(B2[0]))-sum(B2[-1])/max(1,len(B2[-1])))
        print(ind.ljust(6)," / ".join(f"{l} {f(a)}" for l,a in zip(labs,A)),"| z %.2f | 前半の差 %+.1f 後半の差 %+.1f"%(zz,100*d1,100*d2),"★" if abs(zz)>=3 and d1*d2>0 else "△" if abs(zz)>=2 and d1*d2>0 else "")
