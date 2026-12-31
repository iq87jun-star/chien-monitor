#!/usr/bin/env python3
"""Q238 の登録した確かめ: 通ったセルを、Deriv の公開の 1 分足(直近 1 年)で同じ回だけ数え直す。勝ち負けの一致 90% 以上、Deriv の側の勝率 55% 以上でなければ採らない。
使い方: python3 -I -B q238_broker_check.py <q238_build_table.py の表> <Deriv の足の置き場(OTC_NDX/YYYY-MM-DD.json.gz …)>"""
import sys, os, gzip, json; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, datetime as dt
import q238_index_scan as Q
F,G=sys.argv[1:3]; SYM={'NSXUSD':'OTC_NDX','GRXEUR':'OTC_GDAXI','SPXUSD':'OTC_SPC'}; D=dt.date; T0=Q.T0
def deriv(p):
    n=(D(2027,1,2)-T0).days*1440; o=np.full(n,-1,np.int64); c=np.full(n,-1,np.int64); fs=sorted(f for f in os.listdir(os.path.join(G,SYM[p])) if f.endswith('.json.gz')); b=int(dt.datetime(2011,1,1,tzinfo=Q.U).timestamp())
    for f in fs:
        for x in json.load(gzip.open(os.path.join(G,SYM[p],f))): i=(x['epoch']-b)//60; o[i]=round(float(x['open'])*1000); c[i]=round(float(x['close'])*1000)
    has=o>=0; idx=np.arange(n); last=np.maximum.accumulate(np.where(has,idx,-10**9)); prev=np.r_[-10**9,last[:-1]]; v=np.where(has,o,-1); m=~has&(idx-prev<=10); v[m]=c[prev[m]]; return v,[f[:10] for f in fs]
CELLS=[('A','NSXUSD',26,60,11,1),('A240','NSXUSD',26,60,9,1),('B1','NSXUSD',40,45,12,1),('B2','NSXUSD',41,60,12,1),('B3','NSXUSD',54,60,12,1),('C','GRXEUR',74,15,15,1),('A_SPX','SPXUSD',26,60,11,1)]
for name,p,slot,L,k,sg in CELLS:
    if not os.path.isdir(os.path.join(G,SYM[p])): continue
    v,days=deriv(p)
    if not days: continue
    lo=(D.fromisoformat(days[0])-T0).days; X=Q.Index(F,p); T,S,W,UD,R=Q.entries(X,Q.IX[p][0]); e,C=Q.conditions(X,T,S,W); m=(S==slot)&C[k]&(R>=L)&(UD>=lo); have=set(days); t=T[m]; h=(X.val(t+L)-X.val(t))*sg; ok=(X.val(t+L)>=0); a=v[t]; b=v[t+L]; both=ok&(a>=0)&(b>=0); wh=h>5; wd=(b-a)*sg>5; q=lambda w:'%.1f%%(%d/%d)'%(100*w.mean(),w.sum(),len(w)) if len(w) else '-'
    print('%-6s %s %s %d分 %s: 足のある日 %s〜%s(%d 日) HistData の同じ期間 %s | 両方で数えた回 HistData %s Deriv %s 一致 %.1f%% 相関 %.3f'%(name,p,Q.hm(slot),L,Q.CN[k],days[0],days[-1],len(days),q(wh[ok]),q(wh[both]),q(wd[both]),100*(wh==wd)[both].mean(),np.corrcoef(h[both],((b-a)*sg)[both])[0,1]))
    bad=np.where(both&(wh!=wd))[0]; print('     食い違い',[((T0+dt.timedelta(minutes=int(t[i]))).isoformat(),int(h[i])/1000,int((b-a)[i])/1000) for i in bad][:6])
