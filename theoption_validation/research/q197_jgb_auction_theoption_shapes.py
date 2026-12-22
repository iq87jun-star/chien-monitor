"""Q197: 国債の入札の日の USDJPY の買いを、theoption の商品の形(15 分・正時判定の 1 時間・翌朝 06:00 判定)に置き換えた場合と、年限の横展開。
使い方: python3 -I q197_jgb_auction_theoption_shapes.py <15 分きざみのフォルダ> <calendars のフォルダ>
"""
import sys,os,json,math,datetime as dt,numpy as np
Q,C=sys.argv[1],sys.argv[2]; T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900); ND=N//96
days=[(T0+dt.timedelta(days=i)).date() for i in range(ND)]; DI={d:i for i,d in enumerate(days)}; wk=[d for d in days if d.weekday()<5]
J=json.load(open(os.path.join(C,"jgb_auction_dates.json"),encoding="utf-8")); D=lambda xs:{dt.date.fromisoformat(x) for x in xs}
S={"30 年債":D(J["30年債"]),"20 年債":D(J["20年債"]),"40 年債":D(J["40年債"]),"超長期まとめ":D(J["20年債"])|D(J["30年債"])|D(J["40年債"]),"10 年債":D(J["10年債"])}; allauc=set().union(*[D(v) for v in J.values()]); S["(入札の無い平日)"]=set(d for d in wk if d not in allauc)
z=np.load(os.path.join(Q,"USDJPY.npz")); sp=z["ask"]-z["bid"]; lim=3*np.nanmedian(sp[np.arange(N)%4==0]); m=np.where(sp<=lim,(z["bid"]+z["ask"])/2,np.nan)
W=(("12:45 → 13:00(15 分)",15,16,0.5405),("13:00 → 14:00(1 時間)",16,20,0.5263),("14:00 → 15:00(1 時間)",20,24,0.5263),("12:45 → 翌 05:45(翌朝)",15,83,0.5128),("13:00 → 翌 05:45(翌朝)",16,83,0.5128))
for sn,ds in S.items():
    print("==",sn)
    for wn,a,b,be in W:
        o=[[0,0],[0,0]]
        for d in sorted(ds):
            if d not in DI or d.weekday()>4 or (b==83 and d.weekday()==4 and False): continue
            s=DI[d]*96+a; x=DI[d]*96+b
            if np.isnan(m[s]) or np.isnan(m[x]): continue
            k=int(d.year>=2020); o[k][0]+=1; o[k][1]+=int(round(m[x],3)>round(m[s],3))
        (n1,k1),(n2,k2)=o; zf=lambda n,k:(k/n-be)/math.sqrt(be*(1-be)/n)
        if n1<60 or n2<50: print("  %s: 回数不足(%d / %d)%.1f%% → %.1f%%"%(wn,n1,n2,100*k1/max(1,n1),100*k2/max(1,n2))); continue
        print("  %s: %.1f%%(z %+.1f, n%d)→ %.1f%%(z %+.1f, n%d)| 分岐 %.1f%% %s"%(wn,100*k1/n1,zf(n1,k1),n1,100*k2/n2,zf(n2,k2),n2,100*be,"← 通過" if zf(n1,k1)>=3.0 and zf(n2,k2)>=2.0 and sn[0]!="(" else ""))
