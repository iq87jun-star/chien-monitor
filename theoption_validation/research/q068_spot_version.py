"""Q068: 今の脚を「通常の FX(値幅で損益が決まる)」として売買した場合の 1 回あたりの平均の値幅(pip)。ユーザー「その他別で自動売買は出来ませんか」。
通常の FX は国内の登録業者で自動売買(MT4/MT5 の EA・API)が認められている。勝ち負けではなく値幅 − スプレッドが損益になるので、平均の値幅がスプレッド(円ペアで 0.2〜1.0 pip 程度)を十分に上回るかを見る。
(1) USDJPY: 建ての前 4 時間に下げた日に買い、NY の終値の直前(20:59 UTC)で決済。建て 00:00 / 02:00 / 05:00 JST。FXCM 1 分足の中値。
(2) 仲値: ゴトー日の 09:55:00 + 数秒に売り、10:05 に買い戻し。5 通貨、ティックの中値(516 日)。
使い方: python3 -I q068_spot_version.py <q063 キャッシュ.json> <ティックの置き場>
"""
import sys,os,json,datetime as dt,math,statistics,glob,lzma,struct,bisect,collections
M=json.load(open(sys.argv[1])); TD=sys.argv[2]; h="2021-12"
def g(x): return M.get(x.strftime("%m/%d/%Y %H:%M"))
def rep(name,v):   # v=(date, pips)
    x=[p for d,p in v]; a=[p for d,p in v if d<h]; b=[p for d,p in v if d>=h]
    mu=statistics.mean(x); se=statistics.stdev(x)/len(x)**.5
    yr=collections.defaultdict(list)
    for d,p in v: yr[d[:4]].append(p)
    neg=sum(1 for y,vv in yr.items() if sum(vv)<0)
    print(name.ljust(30),"n %4d 平均 %+.2f pip(前半 %+.2f / 後半 %+.2f)t %.1f 中央値 %+.2f 標準偏差 %.1f 勝率 %.1f%% | 年合計がマイナスの年 %d/%d"%(len(x),mu,statistics.mean(a),statistics.mean(b),mu/se,statistics.median(x),statistics.stdev(x),100*sum(p>0 for p in x)/len(x),neg,len(yr)))
print("(1) USDJPY 買い(直前 4 時間に下げた日)→ 06:00 JST(NY 終値の直前)で決済。スプレッド差し引き前")
for k,lab in ((6,"00:00 建て"),(4,"02:00 建て"),(1,"05:00 建て")):
    v=[]; d=dt.date(2016,12,1)
    while d<=dt.date(2026,11,27):
        if d.weekday()<4:
            x=dt.datetime(d.year,d.month,d.day,21); j=None
            for mm in (59,58,57,56,55):
                j=g(dt.datetime(d.year,d.month,d.day,20,mm))
                if j: break
            e=x-dt.timedelta(hours=k); p=g(e); q=g(e-dt.timedelta(hours=4))
            if j and p and q and p<q: v.append((str(d),(j-p)*100))
        d+=dt.timedelta(days=1)
    rep(lab,v)
print("\n(2) 仲値: ゴトー日に売り → 10:05 に買い戻し(ティックの中値)。スプレッド差し引き前")
def load(f):
    b=open(f,"rb").read()
    if not b: return None
    try: b=lzma.decompress(b)
    except Exception: return None
    ts=[];m=[];sp=[]
    for i in range(0,len(b),20):
        ms,a,bd,_,_=struct.unpack(">IIIff",b[i:i+20]); ts.append(ms); m.append((a+bd)/2000); sp.append((a-bd)/10)
    return ts,m,sp
def at(ts,m,ms):
    i=bisect.bisect_right(ts,ms)-1
    return None if i<0 or ms-ts[i]>60000 else m[i]
for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
    for off in (0,2,5):
        v=[];sps=[]
        for f0 in sorted(glob.glob(f"{TD}/{p}_*_0.bi5")):
            dd=os.path.basename(f0).split("_")[1]; f1=f0[:-5]+"1.bi5"
            if not os.path.exists(f1): continue
            a=load(f0); b=load(f1)
            if not a or not b or not a[0] or not b[0]: continue
            e=at(a[0],a[1],55*60000+off*1000); j=at(b[0],b[1],5*60000)
            if e and j: v.append((dd,(e-j)*100)); sps.append(at(a[0],a[2],55*60000+off*1000))
        rep("%s +%d 秒に売り"%(p,off),v)
    print("   ",p,"09:55 のスプレッド(Dukascopy、pip)中央値 %.2f / 平均 %.2f"%(statistics.median(sps),statistics.mean(sps)))
