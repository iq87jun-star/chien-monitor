"""Q046: 月末脚の仕組み(株高の月の月末、ロンドン 15:00 → 16:00 にドルが売られる)の確認。同じ日・同じ時刻に、未使用のドル通貨でも同じ向きか。
事前登録: 株高の月に USDCHF・USDCAD・USDJPY が LOW(ドル売り)で損益分岐 52.63% を上回るなら仕組みの裏づけ。3 通貨の合算が 50% 前後なら、現行 3 通貨(特に GBPUSD)だけの偶然の疑いが強まる。
株安の月(現行は見送り)も参考に出す。FXCM 1 分足の中値。  使い方: python3 -I q046_monthend_usd.py <FXCM の置き場>
"""
import sys,os,csv,gzip,glob,json,datetime as dt,collections
F=sys.argv[1]; D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data")
M=json.load(open(f"{D}/trades_newlegs_10y.json"))["M"]; days={r[1]:r[3] for r in M}
def bst(d):
    def ls(y,m):
        x=dt.date(y,m,31)
        while x.weekday()!=6: x-=dt.timedelta(days=1)
        return x
    return ls(d.year,3)<=d<ls(d.year,10)
T={}
for ds in days:
    d=dt.date.fromisoformat(ds); e=dt.datetime(d.year,d.month,d.day,15-(1 if bst(d) else 0)); T[ds]=(e.strftime("%m/%d/%Y %H:%M"),(e+dt.timedelta(hours=1)).strftime("%m/%d/%Y %H:%M"))
want={x for v in T.values() for x in v}; PX={}
PAIRS=("EURUSD","GBPUSD","AUDUSD","USDCHF","USDCAD","USDJPY")
for p in PAIRS:
    for f in glob.glob(f"{F}/{p}_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(f,"rt")):
                if r[0][:16] in want: PX[(p,r[0][:16])]=(float(r[1])+float(r[5]))/2
        except Exception: pass
def rate(p,up,lo="0",hi="9"):
    w=n=0
    for ds,s in days.items():
        if (s>0)!=up or not lo<=ds<hi: continue
        a,b=PX.get((p,T[ds][0])),PX.get((p,T[ds][1]))
        if a is None or b is None or a==b: continue
        usd_down=(b>a) if p.endswith("USD") else (b<a); n+=1; w+=usd_down
    return w,n
print("ドル売りの向き(xxxUSD は HIGH、USDxxx は LOW)に動いた割合。損益分岐 52.63 / 合格線 55.63")
for up,lab in ((True,"株高の月"),(False,"株安の月")):
    print("==",lab)
    tot=[0,0]
    for p in PAIRS:
        w,n=rate(p,up); a=rate(p,up,"0","2021-12"); b=rate(p,up,"2021-12","9")
        print(p,"%.1f%% (%d/%d) 前半 %.1f 後半 %.1f"%(100*w/n,w,n,100*a[0]/max(1,a[1]),100*b[0]/max(1,b[1])),"← 現行の脚" if p in PAIRS[:3] else "")
        if p in PAIRS[3:]: tot[0]+=w; tot[1]+=n
    print("未使用の 3 通貨の合算 %.1f%% (%d/%d)"%(100*tot[0]/tot[1],tot[0],tot[1]))
