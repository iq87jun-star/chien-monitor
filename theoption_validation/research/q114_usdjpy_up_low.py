"""Q114: USDJPY 直前 4 時間に上げた日に LOW(判定 06:00 JST)。00:00・02:00・05:00 JST、火〜金。FXCM の中値(毎時 :00 のキャッシュ + 判定は 20:55〜59 UTC の最後の値)。
使い方: python3 -I q114_usdjpy_up_low.py <q067 キャッシュ> <q039 キャッシュ>
"""
import sys,json,math,datetime as dt,collections,statistics
H=json.load(open(sys.argv[1])); RAW=json.load(open(sys.argv[2])); BE=1/1.95; h="2021-12"; LEG={"00:00":15,"02:00":17,"05:00":20}
def hx(p,d,hh): return H[p].get(d.strftime("%m/%d/%Y")+" %02d:00"%hh)
def jd(d): return next((RAW["USDJPY"][d.strftime("%m/%d/%Y")+" 20:%02d"%m] for m in (59,58,57,56,55) if d.strftime("%m/%d/%Y")+" 20:%02d"%m in RAW["USDJPY"]),None)
def rep(lab,v):
    if len(v)<50: print("  ",lab,"本数不足",len(v)); return
    w=[x[1] for x in v]; n=len(w); a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; r12=[x[1] for x in v if x[0]>="2025-12"]; yrs=collections.defaultdict(list)
    for d_,x in v: yrs[d_[:4]].append(x)
    print("  %s %.1f%%(前半 %.1f / 後半 %.1f)n %d z %.2f 年 %d/10 直近 12 か月 %.1f(%d)"%(lab.ljust(20),100*sum(w)/n,100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),n,(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n),sum(sum(y)/len(y)>BE for k,y in yrs.items() if "2017"<=k<="2026"),100*sum(r12)/max(1,len(r12)),len(r12)))
T=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<4:   # UTC の月〜木 = JST の火〜金
        j=jd(d)
        for lab,hh in LEG.items():
            p,q=hx("USDJPY",d,hh),hx("USDJPY",d,hh-4)
            if j and p and q and p>q:
                w=round(j,3)<round(p,3); T[lab].append((str(d),w))
                e1,e0,g1,g0,a1,a0=hx("EURJPY",d,hh),hx("EURJPY",d,hh-4),hx("GBPJPY",d,hh),hx("GBPJPY",d,hh-4),hx("AUDUSD",d,hh),hx("AUDUSD",d,hh-4)
                if all((e1,e0,g1,g0,a1,a0)):
                    uj=math.log(p/q); yen=(math.log(e1/e0)+math.log(g1/g0)+(math.log(a1/a0)+uj))/3; usd=uj-((math.log(e1/e0)-uj)+(math.log(g1/g0)-uj)+math.log(a1/a0))/3
                    T[lab+(" 円安が主因" if yen>=usd-uj*0 and yen>= (uj-yen) else " ドル高が主因")].append((str(d),w))
                big=abs(math.log(p/q))*1e4>=15; T[lab+(" 上げ幅 15bp 以上" if big else " 上げ幅 15bp 未満")].append((str(d),w))
    d+=dt.timedelta(days=1)
print("USDJPY 直前 4 時間に上げた → LOW(損益分岐 51.28、基準 54.28)")
for k in sorted(T): rep(k,T[k])
