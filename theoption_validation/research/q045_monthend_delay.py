"""Q045: 月末脚(EURUSD・GBPUSD・AUDUSD HIGH、ロンドン最終営業日 15:00 → 16:00 ロンドン時間、S&P が月間プラスの月)の建ての遅れ。FXCM 1 分足の中値。
使い方: python3 -I q045_monthend_delay.py <FXCM の置き場>
"""
import sys,os,csv,gzip,glob,json,datetime as dt
F=sys.argv[1]; D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data"); OFF=(-5,-2,-1,0,1,2,5,10)
me=[r for r in json.load(open(f"{D}/trades_newlegs_10y.json"))["M"] if r[3]>0]
def bst(d):
    def last_sun(y,m):
        x=dt.date(y,m,31)
        while x.weekday()!=6: x-=dt.timedelta(days=1)
        return x
    return last_sun(d.year,3)<=d<last_sun(d.year,10)
need={}
for p,ds,w,s in me:
    d=dt.date.fromisoformat(ds); off=1 if bst(d) else 0
    e=dt.datetime(d.year,d.month,d.day,15-off); x=e+dt.timedelta(hours=1)
    need[(p,ds)]=(e,x)
PX={}
for p in ("EURUSD","GBPUSD","AUDUSD"):
    want={}
    for (pp,ds),(e,x) in need.items():
        if pp!=p: continue
        for o in OFF: want[(e+dt.timedelta(minutes=o)).strftime("%m/%d/%Y %H:%M")]=1
        want[x.strftime("%m/%d/%Y %H:%M")]=1
    for f in glob.glob(f"{F}/{p}_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(f,"rt")):
                if r[0][:16] in want: PX[(p,r[0][:16])]=(float(r[1])+float(r[5]))/2
        except Exception: pass
res=[]
for (p,ds),(e,x) in need.items():
    j=PX.get((p,x.strftime("%m/%d/%Y %H:%M"))); es=[PX.get((p,(e+dt.timedelta(minutes=o)).strftime("%m/%d/%Y %H:%M"))) for o in OFF]
    if j is None or None in es: continue
    res.append((ds,[j>a for a in es]))
print("月末脚 本数",len(res),"/",len(me),"損益分岐 52.63(1.90 倍)/ 合格線 55.63")
print("区分",*[("%+d分"%o).rjust(6) for o in OFF])
for lab,sub in (("全体",res),("前半",[r for r in res if r[0]<"2021-12"]),("後半",[r for r in res if r[0]>="2021-12"])):
    print(lab,len(sub),*[("%.1f"%(100*sum(r[1][k] for r in sub)/len(sub))).rjust(6) for k in range(len(OFF))])
