"""Q071: 株価指数オプションの「売り」の一次見積もり(無料の日足だけ)。ユーザー「オプション売り買いの優位は作れますか」。
(1) 予想変動率の指数(VIX / 日経平均 VI)と、その後 21 営業日の実際の変動率。
(2) 21 営業日ごとに 1 か月物を売って満期まで持つ模擬。価格は Black-Scholes(金利 0)、IV = 指数 × 0.9、費用 = 受け取る / 払う保険料の 2%。
    形: ATM の両側売り / 外側 1σ の両側売り / 1σ 売り + 2σ 買い(損失を限定)。損益は元本(指数 × 倍率)に対する % 。
注意: 実際の建値・スキュー(下側ほど IV が高い)・証拠金・途中の値洗いは入っていない。一次見積もり。
使い方: python3 -I q071_option_selling.py <gspc.json> <vix.json> <n225.json> <nkvi.csv>
"""
import sys,json,csv,math,datetime as dt,statistics
def yahoo(f):
    r=json.load(open(f))["chart"]["result"][0]; q=r["indicators"]["quote"][0]["close"]
    return {str(dt.datetime.utcfromtimestamp(t+12*3600).date()):c for t,c in zip(r["timestamp"],q) if c}
def nk(f): return {r[0].replace("/","-"):float(r[1]) for r in csv.reader(open(f,encoding="cp932")) if r and r[0][:2]=="20"}
N=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
def bs(S,K,s,T,call):
    d1=(math.log(S/K)+s*s*T/2)/(s*math.sqrt(T)); d2=d1-s*math.sqrt(T)
    return S*N(d1)-K*N(d2) if call else K*N(-d2)-S*N(-d1)
H=21; T=H/252; COST=0.02; HAIR=0.9
def run(name,px,vi,split,start=0):
    ds=[d for d in sorted(px) if d in vi]; out=[]; vrp=[]
    for i in range(start,len(ds)-H,H):
        S0=px[ds[i]]; S1=px[ds[i+H]]; iv=vi[ds[i]]/100; s=iv*HAIR; sd=s*math.sqrt(T)
        rets=[math.log(px[ds[j+1]]/px[ds[j]]) for j in range(i,i+H)]; rv=math.sqrt(sum(x*x for x in rets)*252/H); vrp.append((ds[i],iv,rv))
        def pos(legs):   # legs = [(K, call, 枚数(売り = −1))]
            pnl=0
            for K,c,q in legs:
                p=bs(S0,K,s,T,c); pay=max(0,S1-K) if c else max(0,K-S1); pnl+=q*(pay-p)-abs(q)*p*COST
            return 100*pnl/S0
        k1u,k1d,k2u,k2d=S0*math.exp(sd),S0*math.exp(-sd),S0*math.exp(2*sd),S0*math.exp(-2*sd)
        out.append((ds[i],pos([(S0,True,-1),(S0,False,-1)]),pos([(k1u,True,-1),(k1d,False,-1)]),pos([(k1u,True,-1),(k1d,False,-1),(k2u,True,1),(k2d,False,1)]),100*(S1/S0-1)))
    print("\n== %s  %s 〜 %s(%d 回、21 営業日ごと)"%(name,out[0][0],out[-1][0],len(out)))
    hi=sum(iv>rv for _,iv,rv in vrp)/len(vrp); print("予想変動率(指数)平均 %.1f%% / 実際 平均 %.1f%% / 指数のほうが高かった回 %.0f%%"%(100*statistics.mean(v[1] for v in vrp),100*statistics.mean(v[2] for v in vrp),100*hi))
    res={}
    for col,lab in ((1,"ATM 両側売り"),(2,"外側 1σ 両側売り"),(3,"1σ 売り + 2σ 買い")):
        def st(rows):
            x=[r[col] for r in rows]; m=statistics.mean(x); sd_=statistics.pstdev(x); cum=pk=dd=0
            for v in x: cum+=v; pk=max(pk,cum); dd=max(dd,pk-cum)
            return m,m/(sd_/math.sqrt(len(x))),100*sum(v>0 for v in x)/len(x),min(x),dd,len(x)
        a=st(out); b=st([r for r in out if r[0]<split]); c=st([r for r in out if r[0]>=split]); res[lab]=a
        print("%s: 1 回の平均 %+.3f%%(t %.1f)勝ち %.0f%% 最悪の 1 回 %.1f%% 最大の落ち込み %.1f%% → 平均 ÷ 落ち込み %.3f | 前半 %+.3f(t %.1f) 後半 %+.3f(t %.1f)"%(lab.ljust(12),a[0],a[1],a[2],a[3],a[4],a[0]/a[4],b[0],b[1],c[0],c[1]))
    w=sorted(out,key=lambda r:r[1])[:3]; print("ATM 売りの最悪 3 回:"," / ".join("%s %.1f%%(指数 %+.0f%%)"%(r[0],r[1],r[4]) for r in w))
    return res,out
sp,_=run("S&P500 × VIX",yahoo(sys.argv[1]),yahoo(sys.argv[2]),"2013-06")
for s0 in (7,14): run("S&P500 × VIX(開始日を %d 日ずらす)"%s0,yahoo(sys.argv[1]),yahoo(sys.argv[2]),"2013-06",s0)
npx=yahoo(sys.argv[3]); nv=nk(sys.argv[4]); res,out=run("日経平均 × 日経 VI",npx,nv,"2025-01")
L=max(npx); S=npx[L]; print("\n日経平均 %s = %.0f。ミニオプション(× 100)1 枚の元本 = %.0f 万円"%(L,S,S*100/1e4))
for lab,a in res.items(): print("%s: ミニ 1 組で 1 回の平均 %+.0f 円、最悪の 1 回 %.0f 円(日経 VI の期間)"%(lab,a[0]/100*S*100,a[3]/100*S*100))
for lab,a in sp.items(): print("%s: S&P の 26 年の比率を日経ミニ 1 組に当てはめると 平均 %+.0f 円 / 最悪の 1 回 %.0f 円 / 最大の落ち込み %.0f 円"%(lab,a[0]/100*S*100,a[3]/100*S*100,a[4]/100*S*100))
