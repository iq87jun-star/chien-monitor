"""Q034: 仲値 5 本(ゴトー日 09:55 LOW)× 日足のテクニカル指標 7 種(RSI + Q033 の 6 種、帯も同じで固定)。
日足は FXCM 1 分足の中値(終値)から 21:00 UTC 締めで作る。CHFJPY = USDJPY÷USDCHF、CADJPY = USDJPY÷USDCAD。
基準: 両端の帯の差 5pt 以上、z 3.0 以上(同じ日の 5 本は連動するので z を 1.92 で割る)、前半 / 後半で同じ向き。
使い方: python3 -I q034_nakane_indicator_cross.py <FXCM の置き場> <日足のキャッシュ.json>
"""
import sys,os,csv,gzip,glob,json,datetime as dt,bisect,math,statistics
F,CACHE=sys.argv[1],sys.argv[2]; HERE=os.path.dirname(os.path.abspath(__file__)); D=os.path.join(HERE,"data")
src=open(os.path.join(HERE,"q033_indicator_cross.py"),encoding="utf-8").read()
exec(src[src.index("def ema"):src.index("SER={}")])   # ema / indicators を Q033 と共通にする
def minute(b):
    out={}
    for f in glob.glob(f"{F}/{b}_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(f,"rt")):
                if r[0][:1].isdigit(): out[r[0][:16]]=(float(r[4])+float(r[8]))/2
        except Exception: pass
    return out
def daily(m):
    bars={}
    for ts,c in m.items():
        k=dt.datetime.strptime(ts,"%m/%d/%Y %H:%M"); end=(k+dt.timedelta(days=1)).replace(hour=21,minute=0) if k.hour>=21 else k.replace(hour=21,minute=0)
        b=bars.get(end)
        if b is None: bars[end]=[k,c,c,c,k,c]
        else:
            if k<b[0]: b[0]=k; b[1]=c
            if k>b[4]: b[4]=k; b[5]=c
            b[2]=max(b[2],c); b[3]=min(b[3],c)
    return {k.isoformat():[b[1],b[2],b[3],b[5]] for k,b in bars.items() if k.weekday()<5}
if os.path.exists(CACHE): DAY=json.load(open(CACHE))
else:
    U=minute("USDJPY"); DAY={"USDJPY":daily(U)}
    for p in ("EURJPY","GBPJPY"): DAY[p]=daily(minute(p))
    for p,b in (("CHFJPY","USDCHF"),("CADJPY","USDCAD")):
        m=minute(b); DAY[p]=daily({k:U[k]/v for k,v in m.items() if k in U})
    json.dump(DAY,open(CACHE,"w"))
def rsi(c):
    out=[None]*len(c); ag=al=0
    for i in range(1,len(c)):
        ch=c[i]-c[i-1]; g=max(ch,0); l=max(-ch,0)
        if i<14: ag+=g; al+=l; continue
        if i==14: ag=(ag+g)/14; al=(al+l)/14
        else: ag=(ag*13+g)/14; al=(al*13+l)/14
        out[i]=100-100/(1+ag/al) if al>0 else 100
    return out
SER={}
for p,dd in DAY.items():
    ks=sorted(dd); bs=[dd[k] for k in ks]; iv=indicators(bs); rv=rsi([b[3] for b in bs])
    for o,r in zip(iv,rv):
        if r is not None: o["RSI"]=0 if r<40 else 1 if r<60 else 2
    SER[p]=([dt.datetime.fromisoformat(k) for k in ks],iv)
rows=[]
for i,d,w,st,po,c in json.load(open(f"{D}/trades_nakane_10y.json")):
    p=i[:6]; e=dt.datetime.fromisoformat(d)+dt.timedelta(minutes=55); ks,iv=SER[p]; k=bisect.bisect_right(ks,e)-1
    if k<0 or (e-ks[k]).days>4: continue
    rows.append((i,d,w,c,iv[k]))
def z(a,b):
    if len(a)<20 or len(b)<20: return 0
    p=(sum(a)+sum(b))/(len(a)+len(b)); se=math.sqrt(p*(1-p)*(1/len(a)+1/len(b))); return (sum(a)/len(a)-sum(b)/len(b))/se
def f(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-(0)"
LAB={"RSI":("RSI<40","40-60",">=60"),"BB":("%B<0.2","0.2-0.8",">=0.8"),"SMA20":("20日線の下","上"),"SMA200":("200日線の下","上"),"MACD":("MACD 負","正"),"STO":("%K<20","20-80",">=80"),"ADX":("ADX<20","20-30",">=30")}
rs=sorted(rows,key=lambda r:r[1]); h=rs[len(rs)//2][1]
print("仲値 5 本(LOW) n",len(rs),"全体 %.1f"%(100*sum(r[2] for r in rs)/len(rs)),"期間",rs[0][1],"〜",rs[-1][1])
for ind,labs in LAB.items():
    nb=len(labs)
    def bands(sub): return [[r[2] for r in sub if r[4].get(ind)==k] for k in range(nb)]
    A=bands(rs); B1=bands([r for r in rs if r[1]<h]); B2=bands([r for r in rs if r[1]>=h])
    zz=z(A[0],A[-1])/1.92; d1=sum(B1[0])/max(1,len(B1[0]))-sum(B1[-1])/max(1,len(B1[-1])); d2=sum(B2[0])/max(1,len(B2[0]))-sum(B2[-1])/max(1,len(B2[-1]))
    print(ind.ljust(6)," / ".join(f"{l} {f(a)}" for l,a in zip(labs,A)),"| z %.2f | 前半の差 %+.1f 後半の差 %+.1f"%(zz,100*d1,100*d2),"★" if abs(zz)>=3 and d1*d2>0 else "△" if abs(zz)>=2 and d1*d2>0 else "")
    print("       既存の強弱(直前上げ)あり:"," / ".join(f([r[2] for r in rs if r[3] is True and r[4].get(ind)==k]) for k in range(nb)),"| なし:"," / ".join(f([r[2] for r in rs if r[3] is False and r[4].get(ind)==k]) for k in range(nb)))
