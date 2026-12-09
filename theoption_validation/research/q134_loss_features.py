"""Q134: 負ける日の特徴(発注の前に分かるものだけ)。(A) 仲値: 5 通貨の日ごとの勝ち数と損益を、直前の上げ幅・朝からの動き・前夜からの動き・前日の株の大きさ・曜日・ゴトー日の種類・条件の数で分ける。
 (B) USDJPY の夜 3 本: 直前 4 時間の下げ幅・主因・時刻・曜日で分ける。v1.48 の賭け金。q125_legs_15y.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q125_legs_15y.py"),encoding="utf-8").read(); exec(src[:src.index("R=collections.defaultdict(list)")])
T=lambda d,h,m=0: dt.datetime(d.year,d.month,d.day,h,m); SC=1.64*1.25
def spx_ret(d):
    prev=[x for x in sd_ if x<d][-2:]; return None if len(prev)<2 else spx[prev[1]]/spx[prev[0]]-1
NK=[]; UJ=[]; d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    wd=d.weekday()
    if wd<5 and L.is_gotobi(d):
        s=spx_ret(d); kind=L.gotobi_kind(d); km=L.GOTOBI_MULT.get(kind,1.0); wins=n=0; pl=0.0; ups=0
        for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
            b,c,q=at(p,T(d,0,55)),at(p,T(d,1,5)),at(p,T(d,0,30))
            if b and c and q and s is not None:
                k=int(b>q)+int(s>0); ups+=int(b>q)
                if k:
                    st=7000*SC*km*(1.5 if k==2 else 1.0); w=lo(p,b,c); n+=1; wins+=w; pl+=st*0.85 if w else -st
        u=lambda h,m=0: at("USDJPY",T(d,h,m)); pv=last("USDJPY",max(x for x in (d-dt.timedelta(days=i) for i in range(1,5)) if x.weekday()<5))
        if n>=3 and u(0,55) and u(0,30) and u(0) and pv:
            NK.append(dict(d=str(d),wins=wins,n=n,pl=pl,bad=wins<=1,run=(u(0,55)-u(0,30))*100,morn=(u(0,55)-u(0))*100,night=(u(0,55)/pv-1)*100,s=s*100,wd=wd,kind=kind,ups=ups,sup=s>0,mon=d.month))
    if wd<4:
        c=last("USDJPY",d)
        for h_,nm in ((15,"00:00"),(17,"02:00"),(20,"05:00")):
            b,q=at("USDJPY",T(d,h_)),at("USDJPY",T(d,h_-4)); q8=at("USDJPY",T(d,h_-8) if h_>=8 else T(d,0))
            if b and q and c and b<q:
                dr=driver(T(d,h_-4),T(d,h_)); m=1.0 if dr is None else 1.25 if dr[0] else 0.75; st=10000*SC*m; w=hi("USDJPY",b,c)
                UJ.append(dict(d=str(d),w=w,pl=st*0.95 if w else -st,fall=(q/b-1)*10000,yen=None if dr is None else dr[0],h=nm,wd=wd,f8=None if not q8 else q8>q))
    d+=dt.timedelta(days=1)
def nk(title,groups):
    print(title)
    for lab,f in groups:
        x=[r for r in NK if f(r)]
        if len(x)<15: continue
        print("  %s: %d 日 | 全敗に近い日(勝ち 1 本以下)%.0f%% | 勝率 %.1f%% | 1 日の平均 %+.1f 万 | 最悪 %.1f 万"%(lab,len(x),100*sum(r["bad"] for r in x)/len(x),100*sum(r["wins"] for r in x)/sum(r["n"] for r in x),statistics.mean(r["pl"] for r in x)/1e4,min(r["pl"] for r in x)/1e4))
def qs(key,rows):
    v=sorted(r[key] for r in rows); return v[len(v)//4],v[len(v)//2],v[3*len(v)//4]
print("== (A) 仲値(%d 日。全敗に近い日は全体の %.0f%%、5 本とも勝ちは %.0f%%)"%(len(NK),100*sum(r["bad"] for r in NK)/len(NK),100*sum(r["wins"]==r["n"] for r in NK)/len(NK)))
a,b,c=qs("run",NK); nk("直前 25 分(09:30 → 09:55)の USDJPY の動き(銭)",[("%.1f 未満(小さい・下げ)"%a,lambda r:r["run"]<a),("%.1f〜%.1f"%(a,b),lambda r:a<=r["run"]<b),("%.1f〜%.1f"%(b,c),lambda r:b<=r["run"]<c),("%.1f 以上(大きく上げた)"%c,lambda r:r["run"]>=c)])
a2,b2,c2=qs("morn",NK); nk("朝 09:00 → 09:55 の USDJPY の動き(銭)",[("%.1f 未満"%a2,lambda r:r["morn"]<a2),("%.1f〜%.1f"%(a2,b2),lambda r:a2<=r["morn"]<b2),("%.1f〜%.1f"%(b2,c2),lambda r:b2<=r["morn"]<c2),("%.1f 以上"%c2,lambda r:r["morn"]>=c2)])
a3,b3,c3=qs("night",NK); nk("前日の NY 終値 → 09:55 の USDJPY の動き(%)",[("%.2f 未満(円高で来た朝)"%a3,lambda r:r["night"]<a3),("%.2f〜%.2f"%(a3,b3),lambda r:a3<=r["night"]<b3),("%.2f〜%.2f"%(b3,c3),lambda r:b3<=r["night"]<c3),("%.2f 以上(円安で来た朝)"%c3,lambda r:r["night"]>=c3)])
nk("前日の S&P500",[("−1% 以下",lambda r:r["s"]<=-1),("−1〜0%",lambda r:-1<r["s"]<=0),("0〜+1%",lambda r:0<r["s"]<1),("+1% 以上",lambda r:r["s"]>=1)])
nk("上げた通貨の数(5 通貨のうち)",[("0〜1",lambda r:r["ups"]<=1),("2〜3",lambda r:2<=r["ups"]<=3),("4",lambda r:r["ups"]==4),("5",lambda r:r["ups"]==5)])
nk("曜日",[("月火水木金"[i],lambda r,i=i:r["wd"]==i) for i in range(5)])
nk("ゴトー日の種類",[("25 日",lambda r:r["kind"]=="25"),("月末",lambda r:r["kind"]=="eom"),("その他",lambda r:r["kind"]=="other")])
nk("月",[("%d 月"%m,lambda r,m=m:r["mon"]==m) for m in range(1,13)])
nk("期間",[("2012〜16",lambda r:r["d"]<"2016-12"),("2016〜21",lambda r:"2016-12"<=r["d"]<"2021-12"),("2021〜26",lambda r:r["d"]>="2021-12")])
def uj(title,groups):
    print(title)
    for lab,f in groups:
        x=[r for r in UJ if f(r)]
        if len(x)<30: continue
        print("  %s: %d 本 | 勝率 %.1f%% | 1 本の平均 %+.0f 円"%(lab,len(x),100*sum(r["w"] for r in x)/len(x),statistics.mean(r["pl"] for r in x)))
print("== (B) USDJPY の夜(%d 本、勝率 %.1f%%)"%(len(UJ),100*sum(r["w"] for r in UJ)/len(UJ)))
a,b,c=qs("fall",UJ); uj("直前 4 時間の下げ幅(0.01% 単位)",[("%.0f 未満(小さい下げ)"%a,lambda r:r["fall"]<a),("%.0f〜%.0f"%(a,b),lambda r:a<=r["fall"]<b),("%.0f〜%.0f"%(b,c),lambda r:b<=r["fall"]<c),("%.0f 以上(大きい下げ)"%c,lambda r:r["fall"]>=c),("50 以上(0.5% 超)",lambda r:r["fall"]>=50),("100 以上(1% 超)",lambda r:r["fall"]>=100)])
uj("その前の 4 時間も下げていたか",[("下げ続き(8 時間前 > 4 時間前)",lambda r:r["f8"] is True),("直前だけ下げた",lambda r:r["f8"] is False)])
uj("主因",[("円高が主因",lambda r:r["yen"] is True),("ドル安が主因",lambda r:r["yen"] is False)])
uj("曜日(建てる日の前日の UTC)",[("月火水木"[i],lambda r,i=i:r["wd"]==i) for i in range(4)])
# 同じ夜に 3 本とも負ける割合
byd=collections.defaultdict(list)
for r in UJ: byd[r["d"]].append(r)
n3=[v for v in byd.values() if len(v)==3]; print("3 本とも買った夜 %d: 全敗 %.0f%% / 全勝 %.0f%%(独立なら全敗 %.0f%%)"%(len(n3),100*sum(not any(r["w"] for r in v) for v in n3)/len(n3),100*sum(all(r["w"] for r in v) for v in n3)/len(n3),100*(1-sum(r["w"] for r in UJ)/len(UJ))**3))
