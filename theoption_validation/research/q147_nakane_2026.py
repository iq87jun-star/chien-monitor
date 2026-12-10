"""Q147: 2026 年の仲値の不調の原因。q147_cache.py のキャッシュ(09:00〜10:45 JST の毎分の中値)を使う。
使い方: python3 -I q147_nakane_2026.py <q147 キャッシュ> <gspc.json> <gspc_old.json> <to_live.py のある場所>
"""
import sys,json,math,statistics,collections,datetime as dt
X=json.load(open(sys.argv[1])); sys.path.insert(0,sys.argv[4]); import to_live as L
spx={}
for f in sys.argv[2:4]:
    j=json.load(open(f))["chart"]["result"][0]
    for t,c in zip(j["timestamp"],j["indicators"]["quote"][0]["close"]):
        if c: spx[dt.datetime.fromtimestamp(t,dt.timezone.utc).date()]=c
sd_=sorted(spx)
def spx_up(d):
    p=[x for x in sd_ if x<d][-2:]; return None if len(p)<2 else spx[p[1]]>spx[p[0]]
SYN={"CHFJPY":("USDJPY","USDCHF"),"CADJPY":("USDJPY","USDCAD")}
def px(p,d,hm):
    k=d.strftime("%m/%d/%Y")+" "+hm
    if p in SYN:
        a,b=X[SYN[p][0]].get(k),X[SYN[p][1]].get(k); return a/b if a and b else None
    return X[p].get(k)
def at(p,d,hhmm_jst):   # JST の時刻 → UTC の分(同じ日付。09:00〜10:45 JST = 00:00〜01:45 UTC)
    h,m=hhmm_jst; u=(h-9)*60+m
    for k in range(3):
        v=px(p,d,"%02d:%02d"%((u+k)//60,(u+k)%60))
        if v: return v
NK=("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"); per=lambda y: "2026" if y=="2026" else "2023〜25" if y>="2023" else "2016〜22" if y>="2016" else "2012〜15"
# 20 日の円の流れ(USDJPY の 09:00 JST の値で)
uj9={}; d=dt.date(2011,11,1)
while d<=dt.date(2026,12,9):
    v=at("USDJPY",d,(9,0))
    if v: uj9[d]=v
    d+=dt.timedelta(days=1)
ud=sorted(uj9)
def trend(d):
    p=[x for x in ud if x<d]
    if len(p)<21: return None
    return uj9[p[-1]]/uj9[p[-21]]-1
R=collections.defaultdict(list)   # (区分, キー) → [勝ち/値]
d=dt.date(2012,1,2)
while d<=dt.date(2026,12,9):
    if d.weekday()<5:
        go=L.is_gotobi(d); y=str(d.year); s=spx_up(d); tr=trend(d)
        for p in NK:
            v={hm:at(p,d,hm) for hm in ((9,0),(9,30),(9,50),(9,55),(10,0),(10,5),(10,10),(10,15),(10,30),(10,45))}
            if not (v[(9,30)] and v[(9,55)] and v[(10,5)]): continue
            b=v[(9,55)]; bp=lambda x: (x/b-1)*1e4 if x else None
            run=(b/v[(9,30)]-1)*1e4; n=int(run>0)+(int(bool(s)) if s is not None else 0)
            key=("仲値" if go else "仲値以外の日")
            R[(key,"年",y)].append(v[(10,5)]<b); R[(key,"期間",per(y))].append(v[(10,5)]<b)
            if go:
                for hm in ((10,0),(10,5),(10,10),(10,15),(10,30),(10,45)):
                    if v[hm]: R[("判定の時刻","%s %02d:%02d"%(per(y),*hm),"")].append(v[hm]<b)
                for hm in ((9,0),(9,30),(9,50),(10,0),(10,5),(10,10),(10,15),(10,30),(10,45)):
                    if v[hm]: R[("値動きの形(bp、09:55 を 0)",per(y),"%02d:%02d"%hm)].append(bp(v[hm]))
                R[("直前の上げ(bp)",per(y),"09:30→09:55")].append(run)
                R[("条件",per(y),"上げ・株高 %d つ"%n)].append(v[(10,5)]<b)
                if s is not None: R[("前日の株",per(y),"株高" if s else "株安")].append(v[(10,5)]<b)
                R[("直前の上げ",per(y),"上げた" if run>0 else "上げていない")].append(v[(10,5)]<b)
                if tr is not None: R[("20 日の円の流れ",per(y),"円安 1% 超" if tr>0.01 else "円高 1% 超" if tr<-0.01 else "横ばい")].append(v[(10,5)]<b)
                R[("ゴトー日の種類",per(y),L.gotobi_kind(d) or "?")].append(v[(10,5)]<b)
                R[("通貨",per(y),p)].append(v[(10,5)]<b)
                if y=="2026": R[("2026 年の月",d.strftime("%m"),p[:0])].append(v[(10,5)]<b)
                mv=(v[(10,5)]/b-1)*1e4; R[("戻りの大きさ(bp、10:05)",per(y),"平均")].append(mv); R[("戻りの大きさ(bp、10:05)",per(y),"絶対値の平均")].append(abs(mv))
    d+=dt.timedelta(days=1)
def show(sec):
    print("== "+sec)
    for k in sorted(k for k in R if k[0]==sec):
        v=R[k]
        if not v: continue
        if isinstance(v[0],bool): print("  %s %s: %.1f%%(%d 本)"%(k[1],k[2],100*sum(v)/len(v),len(v)))
        else: print("  %s %s: %+.2f(%d)"%(k[1],k[2],statistics.mean(v),len(v)))
for sec in ("仲値","仲値以外の日","判定の時刻","値動きの形(bp、09:55 を 0)","直前の上げ(bp)","戻りの大きさ(bp、10:05)","条件","前日の株","直前の上げ","20 日の円の流れ","ゴトー日の種類","通貨","2026 年の月"): show(sec)
