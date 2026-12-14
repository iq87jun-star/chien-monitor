"""Q154: 木曜ロール(IG の枝 ccr-ae5996e7-aj01lc の候補)を theoption で買える形に移す。FXCM 1 分足の中値、同値は負け。
使い方: python3 -I q154_thu_roll.py <q125 のキャッシュ json> <rates_tbl.py・rates_old.py(IG の枝 research/ig_binary)のある場所>
"""
import json,sys,datetime as dt,math,collections
from zoneinfo import ZoneInfo
sys.path.insert(0,sys.argv[2]); import rates_tbl as R, rates_old as RO
X=json.load(open(sys.argv[1]))
SYN={"AUDJPY":("AUDUSD","USDJPY")}
def raw(p,k):
    if p in SYN:
        a,b=SYN[p]; x,y=X[a].get(k),X[b].get(k); return x*y if x and y else None
    return X[p].get(k)
def at(p,t,n=1):
    for i in range(n):
        v=raw(p,(t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def last(p,d):
    for m in (59,58,57,56,55):
        v=raw(p,d.strftime("%m/%d/%Y")+" 20:%02d"%m)
        if v: return v
def rate(c,d):
    tb=sorted(list(getattr(RO,"RATES",{}).get(c,[]))+list(R.RATES[c])); v=None
    for ds,x in tb:
        if ds<=d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc
def run(lab,ent_min,exitf,winter_only,days=(2,)):
    print("==",lab)
    for p in ("USDJPY","GBPJPY","AUDJPY","EURJPY"):
        res={"gate":[], "nogate":[], "other":[]}
        d=dt.date(2012,1,2)
        while d<=dt.date(2026,8,28):
            if d.weekday()<4:
                roll=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)
                winter=roll.hour==22
                if winter or not winter_only:
                    e=at(p,roll+dt.timedelta(minutes=ent_min)); x=exitf(p,roll,d)
                    if e and x:
                        a,b=rate(p[:3],d),rate("JPY",d)
                        w=round(x,3)<round(e,3)
                        if d.weekday()==2: res["gate" if (a is not None and b is not None and a-b>=2.0) else "nogate"].append((d,w))
                        else: res["other"].append((d,w))
            d+=dt.timedelta(days=1)
        def f(v):
            if not v: return "  -  "
            n=len(v); q=sum(w for _,w in v)/n; return "%.1f%%(n%d,z%+.1f)"%(100*q,n,(q-0.5)/math.sqrt(0.25/n))
        g=res["gate"]; yrs=collections.defaultdict(list)
        for dd,w in g: yrs[dd.year].append(w)
        print(" ",p,"水曜・金利差2pp以上",f(g),"| 前半〜2019",f([v for v in g if v[0].year<2020]),"後半2020〜",f([v for v in g if v[0].year>=2020]),"| 金利差なしの水曜",f(res["nogate"]),"| 他の曜日",f(res["other"]))
        print("     年別:"," ".join("%d:%.0f(%d)"%(y,100*sum(v)/len(v),len(v)) for y,v in sorted(yrs.items())))
nxt=lambda p,roll,d: last(p,d+dt.timedelta(days=1))
run("A: theoption 23H 木曜07:00(冬のみ)→金曜06:00 LOW, 開始ちょうど",0,nxt,True)
run("A2: 同 2分後",2,nxt,True)
run("B: 1H 木曜08:00→09:00 LOW(冬のみ, ロールの1時間後)",60,lambda p,roll,d: at(p,roll+dt.timedelta(minutes=120)),True)
run("C(参考・業者なし): ロール2分後→1時間後 LOW 通年",2,lambda p,roll,d: at(p,roll+dt.timedelta(minutes=60)),False)
run("D(参考): ロール2分後→2時間後 LOW 通年(IG の回と同じ窓)",2,lambda p,roll,d: at(p,roll+dt.timedelta(minutes=120)),False)
run("E(参考): ロール1分前相当(1時間前)→ロール2分後 通年",-60,lambda p,roll,d: at(p,roll+dt.timedelta(minutes=2)),False)
