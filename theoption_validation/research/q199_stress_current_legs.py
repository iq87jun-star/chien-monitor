"""Q199 (1)〜(3): 今の脚を疑う側からの確かめ(本番の実績と計算の比較、判定の値を不利にずらす、勝率の推移)。最後の引数に本番の約定の記録(live_trades_real.csv)。q126_15y_portfolio.py の前半(読み込みと関数)を再利用。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q125_legs_15y.py"),encoding="utf-8").read(); exec(src[:src.index("R=collections.defaultdict(list)")])
import numpy as np
T=lambda d,h,m=0: dt.datetime(d.year,d.month,d.day,h,m); COST={"USDJPY":0.3,"EURUSD":0.3,"AUDUSD":0.5,"EURJPY":0.6,"AUDJPY":0.7,"GBPUSD":0.8,"EURGBP":0.8,"GBPJPY":1.0,"USDCHF":1.0,"CHFJPY":1.5,"CADJPY":1.5,"EURAUD":1.5}
G=collections.defaultdict(list); PAIRS_={}
def add(g,d,p,b,c,long_):
    pip=0.01 if p.endswith("JPY") else 0.0001; G[g].append((d,((c-b) if long_ else (b-c))/pip,COST[p])); PAIRS_.setdefault(g,[]).append(p)
d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    wd=d.weekday()
    if wd<5:
        if L.is_gotobi(d):
            s=spx_up(d)
            for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
                b,c,q=at(p,T(d,0,55)),at(p,T(d,1,5)),at(p,T(d,0,30))
                if b and c and q and s is not None and (int(b>q)+int(s)): add("仲値(10 分、売り)",d,p,b,c,False)
        if wd==0:
            for p in ("EURJPY","AUDJPY"):
                b,c=at(p,T(d,0)-dt.timedelta(hours=2),6),last(p,d)
                if b and c: add("月曜 07:00 の円クロス(23 時間、買い)",d,p,b,c,True)
        if wd in (0,1,2,4) and d.month in (1,4,5,7,8,9,10,11):
            b,c=at("EURGBP",T(d,14)),last("EURGBP",d)
            if b and c: add("EURGBP 23:00(7 時間、売り)",d,"EURGBP",b,c,False)
        if wd<4:
            b,c,q=at("AUDJPY",T(d,17)),last("AUDJPY",d),at("AUDJPY",T(d,13))
            if b and c and q and b<q: add("AUDJPY 02:00 下げた日(4 時間、買い)",d,"AUDJPY",b,c,True)
            c=last("USDJPY",d)
            for h_,nm in ((15,"00:00(6 時間)"),(17,"02:00(4 時間)"),(20,"05:00(1 時間)")):
                b,q=at("USDJPY",T(d,h_)),at("USDJPY",T(d,h_-4))
                if b and q and c and b<q: add("USDJPY "+nm+" 下げた日、買い",d,"USDJPY",b,c,True)
        if wd in (1,2,3):
            t1=T(d,21)-dt.timedelta(hours=22); t0=t1-dt.timedelta(hours=4); p_,q_,j=at("EURAUD",t1),at("EURAUD",t0),last("EURAUD",d); a1,a0=at("AUDUSD",t1),at("AUDUSD",t0)
            if p_ and q_ and j and a1 and a0 and p_>q_ and a1<a0: add("EURAUD 08:00(22 時間、売り)",d,"EURAUD",p_,j,False)
        lastd=dt.date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
        while lastd.weekday()>=5: lastd-=dt.timedelta(days=1)
        if d==lastd:
            prev=[x for x in sd_ if x<d and (x.year,x.month)==(d.year,d.month)]; pm=[x for x in sd_ if x<dt.date(d.year,d.month,1)]
            if prev and pm:
                x=spx[prev[-1]]/spx[pm[-1]]-1; fx=fixt(d)
                for p in ("EURUSD","GBPUSD","AUDUSD"):
                    b,c,e=at(p,fx-dt.timedelta(hours=1)),at(p,fx),at(p,fx+dt.timedelta(hours=1))
                    if b and c and x>0: add("月末の直前 3 通貨(1 時間、買い)",d,p,b,c,True)
                    if c and e and x>0.025: add("月末の直後(1 時間)",d,p,c,e,False)
                b,c,e=at("USDCHF",fx-dt.timedelta(hours=1)),at("USDCHF",fx),at("USDCHF",fx+dt.timedelta(hours=1))
                if b and c and x!=0: add("月末 USDCHF(1 時間)",d,"USDCHF",b,c,x<0)
                if c and e and x>0.025: add("月末の直後(1 時間)",d,"USDCHF",c,e,True)
                c,e=at("USDJPY",fx),at("USDJPY",fx+dt.timedelta(hours=1))
                if c and e and x>0.025: add("月末の直後(1 時間)",d,"USDJPY",c,e,True)
    d+=dt.timedelta(days=1)

d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        for p,hs in (("EURJPY",(15,17)),("GBPJPY",(15,17)),("AUDJPY",(15,))):
            c=last(p,d)
            for h_ in hs:
                b,q=at(p,T(d,h_)),at(p,T(d,h_-4))
                if b and q and c and b<q: add("夜の %s %02d:00"%(p,(h_+9)%24),d,p,b,c,True)
    d+=dt.timedelta(days=1)

import csv,math
LIVE=sys.argv[7] if len(sys.argv)>7 else None
d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        for p in ("EURJPY","GBPJPY"):
            c=last(p,d); b,q=at(p,T(d,20)),at(p,T(d,16))
            if b and q and c and b<q: add("夜の %s 05:00"%p,d,p,b,c,True)
        b,c=at("AUDJPY",T(d,17)),last("AUDJPY",d)
        if b and c: add("AUDJPY 02:00 条件なし",d,"AUDJPY",b,c,True)
    d+=dt.timedelta(days=1)
GR={"仲値の売り":(["仲値(10 分、売り)"],0.5405),"夜の USDJPY":([g for g in G if g.startswith("USDJPY ")],0.5128),"AUDJPY 02:00(下げた日)":(["AUDJPY 02:00 下げた日(4 時間、買い)"],0.5128),
    "夜の EURJPY・GBPJPY":([g for g in G if g.startswith("夜の EURJPY") or g.startswith("夜の GBPJPY")],0.5128),"EURAUD 08:00":(["EURAUD 08:00(22 時間、売り)"],0.5128),
    "月曜 07:00 の円クロス":(["月曜 07:00 の円クロス(23 時間、買い)"],0.5128),"EURGBP 23:00":(["EURGBP 23:00(7 時間、売り)"],0.5128),"AUDJPY 02:00 条件なし":(["AUDJPY 02:00 条件なし"],0.5128)}
TR={gn:sorted((day,pips) for g in gs for (day,pips,cost) in G[g]) for gn,(gs,be) in GR.items()}; RATE={gn:sum(p>0 for _,p in v)/len(v) for gn,v in TR.items()}
print("== (2) 判定の値を不利な側にずらした勝率(15 年)")
print("群 | 回数 | ずらし 0 / 0.1 / 0.2 / 0.3 / 0.5 / 1.0 pip | 損益分岐 | 余裕(分岐に届くずらし)")
for gn,(gs,be) in GR.items():
    v=np.array([p for _,p in TR[gn]]); r=[(v>s).mean() for s in (0,0.1,0.2,0.3,0.5,1.0)]; m=next((s/100 for s in range(0,2001) if (v>s/100).mean()<be),20.0)
    print("%s | %d | %s | %.1f%% | %.2f pip(%s)"%(gn,len(v)," / ".join("%.1f%%"%(100*x) for x in r),100*be,m,"十分" if m>=0.5 else "普通" if m>=0.2 else "薄い"))
print("== (3) 勝率の推移")
for gn,(gs,be) in GR.items():
    v=TR[gn]; yr=collections.defaultdict(list)
    for day,p in v: yr[day.year].append(p>0)
    w=np.array([p>0 for _,p in v],float); n=min(250,len(w)//4); roll=np.convolve(w,np.ones(n)/n,mode="valid")
    print("%s(損益分岐 %.1f%%): 年ごと %s"%(gn,100*be," ".join("%02d:%.0f"%(y%100,100*np.mean(x)) for y,x in sorted(yr.items()))))
    print("   %d 回の区切り: 最低 %.1f%% / 下位 5%% %.1f%% / 中央 %.1f%% / 直近 %.1f%% | 損益分岐を下回った区切りの割合 %.1f%%"%(n,100*roll.min(),100*np.percentile(roll,5),100*np.median(roll),100*roll[-1],100*(roll<be).mean()))
    if gn=="仲値の売り":
        x26=[p>0 for day,p in v if day.year==2026]; k=len(x26); r26=np.mean(x26); rr=np.convolve(w,np.ones(k)/k,mode="valid")
        print("   2026 年(計算、8 月まで): %d 回 %.1f%% → 同じ回数の過去の区切りの中で下から %.1f%%(最低 %.1f%%)"%(k,100*r26,100*(rr<=r26).mean(),100*rr.min()))
if LIVE:
    print("== (1) 本番の実績と 15 年の計算の比較(決済済み)")
    seen=set(); L=[]
    for r in csv.DictReader(open(LIVE,encoding="utf-8-sig")):
        if r["status"]!="Closed" or r["trade_action_id"] in seen: continue
        seen.add(r["trade_action_id"]); k=r["contract"].split("|"); st=dt.datetime.fromisoformat(r["start_time"].replace("Z","+00:00"))+dt.timedelta(hours=9); win=float(r["income"])>float(r["amount"]); a=r["asset"]
        if k[2]=="15M" and st.hour==9: g="仲値の売り"
        elif k[2]=="23H" and a=="USDJPY" and st.hour in (0,2,5): g="夜の USDJPY"
        elif k[2]=="23H" and a=="AUDJPY" and st.hour==2: g="AUDJPY 02:00"
        elif k[2]=="23H" and a in ("EURJPY","GBPJPY") and st.hour in (0,2,5): g="夜の EURJPY・GBPJPY"
        elif a=="EURAUD": g="EURAUD 08:00"
        elif a=="EURGBP": g="EURGBP 23:00"
        elif st.hour==7: g="月曜 07:00 の円クロス"
        else: g="その他"
        L.append((g,win,st.date()))
    print("期間",min(x[2] for x in L),"〜",max(x[2] for x in L),"決済済み",len(L),"本")
    def z(rows,pa):
        e=sum(pa(g) for g,_,_ in rows); v=sum(pa(g)*(1-pa(g)) for g,_,_ in rows); w=sum(x[1] for x in rows); return w,e,(w-e)/math.sqrt(v) if v else 0
    for nm,pa in (("甘い側(AUDJPY 02:00 = 条件なしの勝率)",lambda g:RATE.get("AUDJPY 02:00 条件なし" if g=="AUDJPY 02:00" else g,0.5)),("厳しい側(AUDJPY 02:00 = 下げた日の勝率)",lambda g:RATE.get("AUDJPY 02:00(下げた日)" if g=="AUDJPY 02:00" else g,0.5))):
        print(" ",nm)
        for label,rows in [("全体",L)]+[(g,[x for x in L if x[0]==g]) for g in dict.fromkeys(x[0] for x in L)]+[("今も本番にある群だけ(EURGBP・月曜を除く)",[x for x in L if x[0] not in ("EURGBP 23:00","月曜 07:00 の円クロス","その他")])]:
            w,e,zz=z(rows,pa); print("    %-28s %3d 本 実際 %2d 勝(%.1f%%)| 見込み %.1f 勝(%.1f%%)| z %+.2f"%(label,len(rows),w,100*w/len(rows),e,100*e/len(rows),zz))
