"""Q072: 損失限定のオプション売り(1σ 売り + 2σ 買い、21 営業日)に「売る時期」の条件を付ける。Q071 の続き。
(A) 予想 − 直前 21 日の実際の変動率 が過去 252 日の中央値より大 (B) 指数が直前 5 日に上げた (C) 指数が過去 252 日の中央値より高い
(D) 株価が直前 21 日に下げた時だけ下側(プット)だけ売る。価格は Black-Scholes、IV = 指数 × 0.9、費用 2%。開始日 21 通りを全部使う。
使い方: python3 -I q072_option_timing.py <gspc.json> <vix.json> <n225.json> <nkvi.csv>
"""
import sys,json,csv,math,datetime as dt,statistics
def yahoo(f):
    r=json.load(open(f))["chart"]["result"][0]; q=r["indicators"]["quote"][0]["close"]
    return {str(dt.datetime.fromtimestamp(t+12*3600,dt.timezone.utc).date()):c for t,c in zip(r["timestamp"],q) if c}
def nk(f): return {r[0].replace("/","-"):float(r[1]) for r in csv.reader(open(f,encoding="cp932")) if r and r[0][:2]=="20"}
N=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
def bs(S,K,s,T,call):
    d1=(math.log(S/K)+s*s*T/2)/(s*math.sqrt(T)); d2=d1-s*math.sqrt(T)
    return S*N(d1)-K*N(d2) if call else K*N(-d2)-S*N(-d1)
H=21; T=H/252; COST=0.02; HAIR=0.9
def build(px,vi,warm):
    ds=[d for d in sorted(px) if d in vi]; P=[px[d] for d in ds]; V=[vi[d]/100 for d in ds]; rows=[]
    lr=[0]+[math.log(P[i]/P[i-1]) for i in range(1,len(P))]
    rv=[None]*len(P)
    for i in range(H,len(P)): rv[i]=math.sqrt(sum(x*x for x in lr[i-H+1:i+1])*252/H)
    gap=[None if rv[i] is None else V[i]-rv[i] for i in range(len(P))]
    for i in range(max(warm,H+1),len(P)-H):
        S0,S1=P[i],P[i+H]; s=V[i]*HAIR; sd=s*math.sqrt(T)
        def pos(legs):
            pnl=0
            for K,c,q in legs:
                p=bs(S0,K,s,T,c); pay=max(0,S1-K) if c else max(0,K-S1); pnl+=q*(pay-p)-abs(q)*p*COST
            return 100*pnl/S0
        u1,d1,u2,d2=S0*math.exp(sd),S0*math.exp(-sd),S0*math.exp(2*sd),S0*math.exp(-2*sd)
        ic=pos([(u1,True,-1),(d1,False,-1),(u2,True,1),(d2,False,1)]); ps=pos([(d1,False,-1),(d2,False,1)])
        g=[x for x in gap[i-warm:i] if x is not None]; v=V[i-warm:i]
        rows.append((ds[i],i%H,ic,ps,gap[i]>statistics.median(g),V[i]>V[i-5],V[i]>statistics.median(v),P[i]<P[i-H]))
    return rows
def rep(name,rows,split):
    print("\n== %s  %s 〜 %s"%(name,rows[0][0],rows[-1][0]))
    def st(sel,col):
        ms=[];ts=[];n=0;w=0
        for o in range(H):
            x=[r[col] for r in rows if r[1]==o and sel(r)]
            if len(x)<5: continue
            m=statistics.mean(x); sd_=statistics.pstdev(x) or 1e-9; ms.append(m); ts.append(m/(sd_/math.sqrt(len(x)))); n+=len(x); w+=sum(v>0 for v in x)
        allx=[r[col] for r in rows if sel(r)]
        return (statistics.mean(allx) if allx else 0, statistics.mean(ts) if ts else 0, 100*w/max(1,n), min(allx) if allx else 0, n/H)
    def line(lab,sel,col):
        a=st(sel,col); b=st(lambda r:sel(r) and r[0]<split,col); c=st(lambda r:sel(r) and r[0]>=split,col)
        print("%s 1 回の平均 %+.3f%%(t %.1f)勝ち %.0f%% 最悪 %.1f%% 回数 %.0f | 前半 %+.3f(t %.1f) 後半 %+.3f(t %.1f)"%(lab.ljust(22),a[0],a[1],a[2],a[3],a[4],b[0],b[1],c[0],c[1]))
    al=lambda r:True
    line("両側・条件なし",al,2)
    line("(A) 予想−実際 が大",lambda r:r[4],2); line("    (A) の逆",lambda r:not r[4],2)
    line("(B) 指数が 5 日で上げ",lambda r:r[5],2); line("    (B) の逆",lambda r:not r[5],2)
    line("(C) 指数が高い水準",lambda r:r[6],2); line("    (C) の逆",lambda r:not r[6],2)
    line("下側だけ・条件なし",al,3)
    line("(D) 株価が下げた後",lambda r:r[7],3); line("    (D) の逆",lambda r:not r[7],3)
rep("S&P500 × VIX",build(yahoo(sys.argv[1]),yahoo(sys.argv[2]),252),"2013-06")
rep("日経平均 × 日経 VI(約 3 年、参考)",build(yahoo(sys.argv[3]),nk(sys.argv[4]),252),"2025-06")
