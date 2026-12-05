"""Q105: 月末の値決め直後の脚(4 通貨 + USDJPY、月間上昇 2.5% 超)を含めた全体の成績と配分。q103_monthend_compare.py の前半を再利用。
使い方: EA_ARGS=... python3 -I q105_full_with_new.py <q103 と同じ引数> (環境変数 UJ_CACHE = q093 のキャッシュ)
"""
import sys,os,json,collections,itertools
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q103_monthend_compare.py"),encoding="utf-8").read(); exec(src[:src.index('b=stat(BASE); print("今の形')])
UJ=json.load(open(os.environ["UJ_CACHE"]))["USDJPY"]; K="1H 2.5%超"; C2=collections.defaultdict(float)
def atu(t):
    k=t.strftime("%m/%d/%Y %H:%M"); return UJ.get(k)
for d,x in ME:
    if x>0.025 and str(d)<="2026-08-31":
        fx=fixt(d); b_=atu(fx); c_=next((atu(fx+dt.timedelta(hours=1,minutes=i)) for i in range(4) if atu(fx+dt.timedelta(hours=1,minutes=i))),None)
        if b_ and c_: C2[str(d)]+=10000*(0.9 if round(c_,3)>round(b_,3) else -1)
V["直後UJ"]=[C2.get(d_,0.0) for d_ in days]
def line(lab,wt,sc=1.0):
    t=stat(wt); a=stat(wt,"0",h); c=stat(wt,h,"9"); r3=stat(wt,"2023-09","9")
    print("%s | 月 %.1f | 落ち込み %.1f | 最悪月 %.1f | マイナスの月 %d | 前半 %.1f 後半 %.1f 直近3年 %.1f | 月÷落ち込み %.3f(前半 %.3f 後半 %.3f)"%(lab,t[0]*sc/1e4,t[1]*sc/1e4,t[2]*sc/1e4,t[3],a[0]*sc/1e4,c[0]*sc/1e4,r3[0]*sc/1e4,t[0]/t[1],a[0]/a[1],c[0]/c[1])); return t
b=line("今の形",BASE)
for n5 in (0,1):
    for w_ in (1.0,1.5,2.0):
        wt=dict(BASE); wt[K]=w_; wt["直後UJ"]=w_*n5; line("+ 直後 %d 本 × %d 円"%(4+n5,20200*w_),wt)
print("-- 既存グループの倍率を動かす(直後 5 本 × 40,400 円を足した上で、落ち込みを今に揃えた月平均)")
NEW=dict(BASE); NEW[K]=2.0; NEW["直後UJ"]=2.0; n0=stat(NEW); a0=stat(NEW,"0",h); c0=stat(NEW,h,"9"); res=[]
grp={"月曜":("月曜",),"仲値":("仲値",),"USDJPY":("UJ00","UJ02","UJ05"),"月末の直前":("月末3","USDCHF")}
for combo in itertools.product((0.75,1.0,1.25),repeat=4):
    wt=dict(NEW)
    for (gname,keys),m in zip(grp.items(),combo):
        for k in keys: wt[k]=NEW[k]*m
    t=stat(wt); a=stat(wt,"0",h); c=stat(wt,h,"9"); res.append((t[0]/t[1]/(n0[0]/n0[1]),a[0]/a[1]/(a0[0]/a0[1]),c[0]/c[1]/(c0[0]/c0[1]),combo,t))
res.sort(reverse=True)
for r_ in res[:6]: print("  倍率(月曜・仲値・USDJPY・月末の直前)%s: 効率 全体 %+.1f%% 前半 %+.1f%% 後半 %+.1f%% | 落ち込みを揃えた月 %.1f"%(r_[3],100*(r_[0]-1),100*(r_[1]-1),100*(r_[2]-1),r_[4][0]*n0[1]/r_[4][1]/1e4))
ok=[r_ for r_ in res if r_[1]>=1.03 and r_[2]>=1.03]; print("  前後半とも +3% 以上:",[(r_[3],round(100*(r_[1]-1),1),round(100*(r_[2]-1),1)) for r_ in ok][:5])
# 年別
m0,m1=b[4],n0[4]; y0=collections.defaultdict(float); y1=collections.defaultdict(float)
for k in m0: y0[k[:4]]+=m0[k]; y1[k[:4]]+=m1[k]
print("年別(今 → 直後 5 本 × 40,400):"," ".join("%s %.0f→%.0f"%(y,y0[y]/1e4,y1[y]/1e4) for y in sorted(y0)))
night=[2.02*(2*V[K][n]+2*V["直後UJ"][n]+V["月末3"][n]+V["USDCHF"][n]) for n in range(len(days)) if V[K][n]]; print("月末の夜(直前 + 直後 5 本): 実績の最悪 %d、負けの夜 %d/%d"%(min(night),sum(x<0 for x in night),len(night)))
