import numpy as np, pandas as pd, sys
import backtest as B

def run(mkt):
    c = B.COST[mkt]; O,H,L,C,V = B.load(mkt)
    idx = pd.read_pickle(f'data/{mkt}.pkl')['Close'][B.BENCH[mkt]]
    r = idx/idx.shift(1)-1; idx = idx.where(r.abs()<0.5); idx = (1+idx.pct_change().fillna(0)).cumprod()  # 分割ずれ除去
    up = idx > idx.rolling(200).mean()
    Rcc = C/C.shift(1)-1; sma200 = C.rolling(200,min_periods=200).mean(); sma5=C.rolling(5).mean()
    elig = sma200.notna() & C.notna()
    ew = Rcc.where(elig.shift(1,fill_value=False)).mean(1).fillna(0)
    rows=[]
    def add(l,net,act,tr): rows.extend(B.stats(net,act,ew,tr,l,mkt))
    # R1F
    r5=(C/C.shift(5)-1).where(elig); E=(r5.rank(axis=1,pct=True)<=0.10)&up.values[:,None]
    net,act=B.fixed_hold(E,5,Rcc,c); add('R1F',net,act,B.trades_fixed(E,C,5,c))
    # C1F（C1 と同じループ）
    sig=((C>sma200)&(B.rsi(C,2)<10)&up.values[:,None])
    Cv,Sv,S5=C.to_numpy(float),sig.to_numpy(bool),sma5.to_numpy(float); Wv=np.zeros(C.shape); cv=np.zeros(len(C)); tl=[]
    n=len(C)
    for j in range(C.shape[1]):
        i=0
        while i<n-1:
            if Sv[i,j]:
                k=i+1
                while k<n and k-i<10 and not (Cv[k,j]>S5[k,j]) and not np.isnan(Cv[k,j]): k+=1
                k=min(k,n-1)
                if np.isnan(Cv[k,j]): i=k+1; continue
                Wv[i+1:k+1,j]+=1; cv[i+1]+=c; cv[k]+=c; tl.append((C.index[i],Cv[k,j]/Cv[i,j]-1-2*c)); i=k+1
            else: i+=1
    net,act=B.portfolio(Rcc,pd.DataFrame(Wv,index=C.index,columns=C.columns),pd.Series(cv,index=C.index))
    add('C1F',net,act,pd.Series([x[1] for x in tl],index=[x[0] for x in tl]).sort_index())
    # LV
    me=C.groupby(C.index.to_period('M')).tail(1).index
    vol=Rcc.rolling(60).std()
    sc=vol.where(elig).loc[me]; sel=sc.rank(axis=1,pct=True)<=0.10
    held=sel.reindex(C.index).shift(1).ffill().fillna(False).astype(float)
    chg=sel.astype(float).diff().abs().sum(1)/2; cost=pd.Series(0.0,index=C.index); cost.loc[me]=(2*c*chg).values
    tot=held.where(Rcc.notna(),0).sum(1)
    net=((held*Rcc.fillna(0)).sum(1)/tot.replace(0,np.nan)).fillna(0)-(cost.shift(1).fillna(0)/tot.replace(0,np.nan)).fillna(0)
    t=(C.loc[me].shift(-1)/C.loc[me]-1-2*c)[sel].stack().dropna(); t.index=t.index.get_level_values(0)
    add('LV',net,tot,t)
    # TOM
    pos=pd.Series(np.arange(len(C)),index=C.index); flag=pd.Series(0.0,index=C.index); tr=[]
    for d in me[:-1]:
        i=pos[d]
        if i+3<len(C):
            flag.iloc[i+1:i+4]=1
            tr.append((d,(C.iloc[i+3]/C.iloc[i]-1)[elig.loc[d]].mean()-2*c))
    ewa=Rcc.where(elig.shift(1,fill_value=False)).mean(1).fillna(0)
    entry=flag.diff().clip(lower=0).fillna(0); exitd=(-flag.diff().shift(-1)).clip(lower=0).fillna(0)
    net=flag*ewa-c*(entry+exitd)
    add('TOM',net,flag,pd.Series([x[1] for x in tr],index=[x[0] for x in tr]))
    return rows

rows=run('us')+run('jp'); df=pd.DataFrame(rows); df.to_csv('results/summary_round2.csv',index=False)
pd.set_option('display.width',250); print(df.round(3).to_string(index=False))
