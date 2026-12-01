"""Q053: 月曜 × RSI(14)を、金曜の終値を入れた日足(FXCM 20:59 UTC の終値)で計算し直す(追補137 の宿題)。EURJPY と AUDJPY(NZDJPY は元データなし)。
あわせて「RSI 60 以上の通貨は見送り / 半分」にした場合の、全敗の週の数と最長の連敗を見る(Q052 の続き)。
使い方: python3 -I q053_monday_rsi_fri.py <q039 キャッシュ.json>
"""
import sys,os,json,collections,datetime as dt,bisect
RAW=json.load(open(sys.argv[1])); D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data")
def cl(b):
    R={}
    for ts,v in RAW[b].items():
        mm=ts[11:16]
        if mm[:2]=="20" and mm>="20:55":
            d=ts[6:10]+"-"+ts[:2]+"-"+ts[3:5]
            if d not in R or mm>R[d][0]: R[d]=(mm,v)
    return {d:v for d,(m,v) in R.items()}
E=cl("EURJPY"); U=cl("USDJPY"); A=cl("AUDUSD"); AJ={d:U[d]*A[d] for d in U if d in A}
def rsi(series):
    ks=sorted(series); c=[series[k] for k in ks]; out={}; ag=al=0
    for i in range(1,len(c)):
        ch=c[i]-c[i-1]; g=max(ch,0); l=max(-ch,0)
        if i<14: ag+=g; al+=l; continue
        if i==14: ag=(ag+g)/14; al=(al+l)/14
        else: ag=(ag*13+g)/14; al=(al*13+l)/14
        out[ks[i]]=100-100/(1+ag/al) if al>0 else 100
    return out
RS={"EURJPY_N6":rsi(E),"AUDJPY_N6":rsi(AJ)}
rows=[x for x in json.load(open(f"{D}/trades_night_10y.json")) if x[0] in RS]
T=[]
for i,d,w,st,po,c in rows:
    fri=str(dt.date.fromisoformat(d)-dt.timedelta(days=3)); r=RS[i].get(fri)
    if r is None: continue
    T.append((i,d,w,c,r))
def wr(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-"
print("月曜 EURJPY・AUDJPY × 金曜終値の RSI(14)  n",len(T))
for lab,lo,hi in (("全体","0","9"),("前半","0","2021-12"),("後半","2021-12","9")):
    s=[t for t in T if lo<=t[1]<hi]; print(lab,"RSI<40",wr([t[2] for t in s if t[4]<40]),"/ 40-60",wr([t[2] for t in s if 40<=t[4]<60]),"/ >=60",wr([t[2] for t in s if t[4]>=60]),"| <60",wr([t[2] for t in s if t[4]<60]))
for p in RS: s=[t for t in T if t[0]==p]; print(p,"RSI>=60",wr([t[2] for t in s if t[4]>=60]),"<60",wr([t[2] for t in s if t[4]<60]))
print("金曜の強弱との 2×2: 下落×<60",wr([t[2] for t in T if t[3] and t[4]<60]),"下落×>=60",wr([t[2] for t in T if t[3] and t[4]>=60]),"上昇×<60",wr([t[2] for t in T if t[3] is False and t[4]<60]),"上昇×>=60",wr([t[2] for t in T if t[3] is False and t[4]>=60]))
by=collections.defaultdict(list)
for t in T: by[t[1]].append(t)
days=sorted(by)
def streaks(keep):
    best=cur=0; nall=0; ntr=0
    for d in days:
        ts=[t for t in by[d] if keep(t)]
        if not ts: continue
        ntr+=1
        if sum(t[2] for t in ts)==0: cur+=1; nall+=1; best=max(best,cur)
        else: cur=0
    return ntr,nall,best
print("発注した週 / 全敗の週 / 全敗の最長連続: 現行(2 通貨)",streaks(lambda t:True),"| RSI>=60 を見送り",streaks(lambda t:t[4]<60))
print("2017-01〜02 の各週(勝ち数, RSI):",[(d,[(t[0][:3],int(t[2]),round(t[4])) for t in by[d]]) for d in days if "2017-01-09"<=d<="2017-02-20"])
print("2026-11 の各週:",[(d,[(t[0][:3],int(t[2]),round(t[4])) for t in by[d]]) for d in days if d>="2026-10-26"])
