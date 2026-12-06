"""Q107: 脚(グループ)どうしの配分を変えると落ち込みが減るか。v1.40 の形を基準に、8 グループを 0.5〜1.5 倍(0.25 刻み)で総当たり。
月平均を v1.40 に揃えたときの最大の落ち込み(全期間・前半・後半)で比べる。使い方: q105_full_with_new.py と同じ
"""
import sys,os,io,contextlib,itertools
import numpy as np
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q105_full_with_new.py"),encoding="utf-8").read(); src=src[:src.index('print("-- 既存グループ')]
__file__=os.path.join(here,"q105_full_with_new.py")
with contextlib.redirect_stdout(io.StringIO()): exec(src)
B={"月曜":0.5625,"仲値":1.25,"UJ00":1.25,"UJ02":1.25,"UJ05":1.25,"AUDJPY02":1,"EURGBP":1,"EURAUD":1,"月末3":1,"USDCHF":1,K:2.0,"直後UJ":2.0}
GR=[("月曜",("月曜",)),("仲値",("仲値",)),("USDJPY",("UJ00","UJ02","UJ05")),("AUDJPY02",("AUDJPY02",)),("EURGBP",("EURGBP",)),("EURAUD",("EURAUD",)),("月末の直前",("月末3","USDCHF")),("月末の直後",(K,"直後UJ"))]
X=np.array([[2.14*sum(B[k]*V[k][n] for k in ks) for n in range(len(days))] for _,ks in GR])   # 8 × 日
hi=next(n for n,d_ in enumerate(days) if d_>=h); nm=len(set(d_[:7] for d_ in days))
def dd(P):
    c=np.cumsum(P,axis=1); pk=np.maximum.accumulate(np.maximum(c,0),axis=1); return (pk-c).max(axis=1)
grid=(0.5,0.75,1.0,1.25,1.5); W=np.array(list(itertools.product(grid,repeat=8))); res=[]
for i in range(0,len(W),4000):
    w=W[i:i+4000]; P=w@X; avg=P.sum(axis=1)/nm; res.append(np.stack([avg,dd(P),P[:,:hi].sum(axis=1),dd(P[:,:hi]),P[:,hi:].sum(axis=1),dd(P[:,hi:])],axis=1))
R=np.concatenate(res); b=np.where((W==1.0).all(axis=1))[0][0]; base=R[b]
eff=R[:,0]/R[:,1]; ea=R[:,2]/R[:,3]; eb=R[:,4]/R[:,5]; e0,a0,b0=eff[b],ea[b],eb[b]
print("基準(v1.40): 月 %.1f 万、落ち込み %.1f 万(前半 %.1f / 後半 %.1f)"%(base[0]/1e4,base[1]/1e4,base[3]/1e4,base[5]/1e4))
names=[g for g,_ in GR]
def show(idx,lab):
    print(lab)
    for j in idx:
        sc=base[0]/R[j,0]; print("   "+" ".join("%s×%.2f"%(n,x) for n,x in zip(names,W[j]) if x!=1.0) or "   (基準)"); print("      月平均を揃えた落ち込み %.1f 万(前半 %.1f / 後半 %.1f)| 効率の改善 全体 %+.0f%% 前半 %+.0f%% 後半 %+.0f%% | 全体の倍率 ×%.2f"%(R[j,1]*sc/1e4,R[j,3]*sc/1e4,R[j,5]*sc/1e4,100*(eff[j]/e0-1),100*(ea[j]/a0-1),100*(eb[j]/b0-1),sc))
show(np.argsort(-eff)[:5],"全期間の効率が最大の 5 つ(過去に合わせ込んだ値)")
rob=np.minimum(np.minimum(eff/e0,ea/a0),eb/b0); show(np.argsort(-rob)[:5],"全体・前半・後半の改善の最小値が最大の 5 つ(偏りの少ない案)")
ok=(eff/e0>=1.03)&(ea/a0>=1.03)&(eb/b0>=1.03); print("全体・前半・後半とも +3%% 以上の案: %d / %d"%(ok.sum(),len(W)))
print("そのうちグループごとの倍率の平均(どちらへ動かす案が多いか):"," ".join("%s %.2f"%(n,W[ok][:,k].mean()) for k,n in enumerate(names)))
# 1 グループだけ動かした場合
print("1 グループだけ動かす:")
for k,n in enumerate(names):
    out=[]
    for x in grid:
        w=np.ones(8); w[k]=x; j=np.where((W==w).all(axis=1))[0][0]; out.append("×%.2f %+.0f/%+.0f/%+.0f"%(x,100*(eff[j]/e0-1),100*(ea[j]/a0-1),100*(eb[j]/b0-1)))
    print("   %s: %s"%(n," | ".join(out)))
