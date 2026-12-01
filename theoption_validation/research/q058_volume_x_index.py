"""Q058: 出来高 × インデックスの掛け合わせ。ユーザー「取引量とインデックスは掛け合わせられませんか」。
インデックスの信号が出た日のうち、出来高が多い日(直前 20 回の中央値より多い)と少ない日で勝率が違うか(「出来高を伴った動きは強い」の確認)。
(1) AUDJPY 02:00 HIGH: 円の指数が 13→17 UTC に上げた日 × AUDJPY の同じ窓の出来高。 (2) USDJPY 02:00 HIGH: USDJPY が下げた日 × USDJPY の出来高。
(3) 仲値 LOW: 前日の S&P が上げた日 × 09:30〜09:54 のティック数。 (4) 仲値: 前日の S&P の出来高(米国株の取引量)が多い上げ / 少ない上げ。
事前登録: 信号ありの日の中で「多い − 少ない」の勝率差 5pt 以上、前半・後半とも同じ向き、z 2.5 以上(仲値は 1.92 で割る)。
使い方: python3 -I q058_volume_x_index.py <時間足> <ティック> <q039 キャッシュ> <q049 キャッシュ> <S&P json> <USDJPY 時間足.csv.gz>
"""
import sys,os,csv,gzip,json,datetime as dt,math,statistics,collections,glob,lzma,struct,bisect
H,TD,C1,C2,SPX,UJH=sys.argv[1:7]; HERE=os.path.dirname(os.path.abspath(__file__)); D=os.path.join(HERE,"data")
src=open(os.path.join(HERE,"q057_volume_signal.py"),encoding="utf-8").read()
exec(src[src.index("def wr(x)"):src.index("def report")]); exec(src[src.index("def hourly_vol"):src.index("rows=json.load")])
exec(src[src.index("PAIRS=(\"USDJPY\""):src.index("for lab,ix in")])   # 仲値のティック → rec[p][dd]=(win, runup, ticks, vol)
def cmp(name,T,adj=1.0):   # T=(date, win, high)
    T=[t for t in T if t[2] is not None]; T.sort(key=lambda t:t[0])
    if len(T)<60: print(name,"本数不足",len(T)); return
    h=T[len(T)//2][0]; a=[t[1] for t in T if t[2]]; b=[t[1] for t in T if not t[2]]
    d=lambda s:100*(sum(t[1] for t in s if t[2])/max(1,sum(1 for t in s if t[2]))-sum(t[1] for t in s if not t[2])/max(1,sum(1 for t in s if not t[2])))
    print(name.ljust(46),"多い",wr(a),"少ない",wr(b),"差 %+.1f | 前半 %+.1f 後半 %+.1f | z %.2f"%(d(T),d([t for t in T if t[0]<h]),d([t for t in T if t[0]>=h]),z(a,b)/adj))
# 指数と価格(FXCM)
RAW=json.load(open(C1)); HH=json.load(open(C2)); BASE=("USDJPY","AUDUSD","EURUSD","GBPUSD","USDCHF","USDCAD")
def vals(k,t):
    p={b:HH[b].get(k+" "+t) for b in BASE}
    if None in p.values(): return None
    return {"USD":0.0,"JPY":-math.log(p["USDJPY"]),"EUR":math.log(p["EURUSD"]),"GBP":math.log(p["GBPUSD"]),"AUD":math.log(p["AUDUSD"]),"CHF":-math.log(p["USDCHF"]),"CAD":-math.log(p["USDCAD"])}
CLU={}
for ts,v in RAW["USDJPY"].items():
    mm=ts[11:16]
    if mm[:2]=="20" and mm>="20:55":
        d=ts[6:10]+"-"+ts[:2]+"-"+ts[3:5]
        if d not in CLU or mm>CLU[d][0]: CLU[d]=(mm,v)
def win_vol(vol):
    w=collections.defaultdict(float)
    for k,x in vol.items():
        if 13<=k.hour<=16 and k.weekday()<4: w[k.date()]+=x
    return rel(w)
print("信号が出た日の中で、出来高が多い日 / 少ない日の勝率")
# (1) AUDJPY 02:00 × 円の指数 × AUDJPY の出来高
hiA=win_vol(hourly_vol("AUDJPY")); T=[];Tn=[]
for i,d,w,st,po,c in json.load(open(f"{D}/trades_night_10y.json")):
    if i!="AUDJPY_02": continue
    u=dt.date.fromisoformat(d)-dt.timedelta(days=1); k=u.strftime("%m/%d/%Y"); v0=vals(k,"13:00"); v1=vals(k,"17:00")
    if not v0 or not v1: continue
    ch={x:v1[x]-v0[x] for x in v0}; j=ch["JPY"]-sum(v for x,v in ch.items() if x!="JPY")/6
    (T if j>0 else Tn).append((d,w,hiA.get(u)))
cmp("(1) AUDJPY 02:00・円の指数が上げた日",T); cmp("    (参考)円の指数が上げていない日",Tn)
# (2) USDJPY 02:00 × 自身の下げ × USDJPY の出来高
uv={}
for r in csv.DictReader(gzip.open(UJH,"rt")):
    x=float(r["volume"])
    if x>0: uv[dt.datetime.strptime(r["timestamp"][:19],"%Y-%m-%d %H:%M:%S")]=x
hiU=win_vol(uv); T=[];Tn=[]; d0=dt.date(2016,12,1)
while d0<=dt.date(2026,8,28):
    if d0.weekday()<4:
        k=d0.strftime("%m/%d/%Y"); a=HH["USDJPY"].get(k+" 13:00"); b=HH["USDJPY"].get(k+" 17:00"); c=CLU.get(str(d0))
        if a and b and c and c[1]!=b: (T if b<a else Tn).append((str(d0),c[1]>b,hiU.get(d0)))
    d0+=dt.timedelta(days=1)
cmp("(2) USDJPY 02:00・自身が下げた日",T); cmp("    (参考)下げていない日",Tn)
# (3)(4) 仲値 × S&P
y=json.load(open(SPX))["chart"]["result"][0]; q=y["indicators"]["quote"][0]
sp=[(dt.datetime.utcfromtimestamp(t).date(),c,v) for t,c,v in zip(y["timestamp"],q["close"],q["volume"]) if c and v]; spd=[s[0] for s in sp]
spvol=rel({s[0]:s[2] for s in sp})
def spx(day):
    i=bisect.bisect_right(spd,day-dt.timedelta(days=1))-1
    return None if i<1 else (sp[i][1]>sp[i-1][1],spvol.get(sp[i][0]))
T=[];Tn=[];T4=[];T4n=[]
for p in PAIRS:
    hi=rel({d:x[2] for d,x in rec[p].items()})
    for d,x in rec[p].items():
        s=spx(dt.date.fromisoformat(d))
        if s is None: continue
        (T if s[0] else Tn).append((d,x[0],hi.get(d))); (T4 if s[0] else T4n).append((d,x[0],s[1]))
cmp("(3) 仲値・前日の株高 × 朝のティック数",T,1.92); cmp("    (参考)前日の株安 × 朝のティック数",Tn,1.92)
cmp("(4) 仲値・前日の株高 × 米国株の出来高",T4,1.92); cmp("    (参考)前日の株安 × 米国株の出来高",T4n,1.92)
