"""Q200: 仲値の売り(ゴトー日 09:55 → 10:05、5 通貨)の 2026 年 1〜8 月の落ち込みを 6 つの角度から見る。
使い方: python3 -I q200_nakane_angles.py <09:00〜10:30 JST の 1 分ごとの json> <gspc.json> <to_live.py のある場所> <15 分きざみのフォルダ> [本番の約定の記録]
json は FXCM の 1 分足から {通貨: {"MM/DD/YYYY HH:MM"(UTC): 仲値}} を作ったもの(USDJPY・EURJPY・GBPJPY・USDCHF・USDCAD)。
"""
import sys,os,json,math,csv,datetime as dt,collections,numpy as np
X=json.load(open(sys.argv[1])); sys.path.insert(0,sys.argv[3]); import to_live as L
j=json.load(open(sys.argv[2]))["chart"]["result"][0]; spx={dt.datetime.fromtimestamp(t,dt.timezone.utc).date():c for t,c in zip(j["timestamp"],j["indicators"]["quote"][0]["close"]) if c}; sd_=sorted(spx)
def spx_up(d):
    prev=[x for x in sd_ if x<d][-2:]; return None if len(prev)<2 else spx[prev[1]]>spx[prev[0]]
SYN={"CHFJPY":("USDJPY","USDCHF"),"CADJPY":("USDJPY","USDCAD")}; PAIRS=("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"); BE=0.5405
def raw(p,k):
    if p in SYN:
        a,b=SYN[p]; x,y=X[a].get(k),X[b].get(k); return x/y if x and y else None
    return X[p].get(k)
def at(p,d,mn,n=3):   # mn = 09:00 JST からの分
    t=dt.datetime(d.year,d.month,d.day)+dt.timedelta(minutes=mn)
    for i in range(n):
        v=raw(p,(t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def per(d): return 0 if d.year<2020 else 1 if d.year<2026 else 2 if d.month<=8 else 3
PN=("2012〜19","2020〜25","26 年 1〜8 月","26 年 9〜12 月")
def fmt(o): return " | ".join("%5.1f%% (%4d)"%(100*o[k][1]/o[k][0],o[k][0]) if o[k][0] else "   —  (   0)" for k in range(4))
days=[]; d=dt.date(2012,1,2)
while d<=dt.date(2026,12,22):
    if d.weekday()<5: days.append(d)
    d+=dt.timedelta(days=1)
GOT=[d for d in days if L.is_gotobi(d)]
uj={d:at("USDJPY",d,0) for d in days}; dd=[d for d in days if uj[d]]; idx={d:i for i,d in enumerate(dd)}
def trend(d):
    i=idx.get(d)
    if i is None or i<20: return None
    r=[abs(math.log(uj[dd[k]]/uj[dd[k-1]])) for k in range(i-19,i+1)]; return uj[d]>uj[dd[i-20]],float(np.mean(r))
vols=sorted(v[1] for v in (trend(d) for d in dd) if v); V1,V2=vols[len(vols)//3],vols[2*len(vols)//3]
print("期間の列:"," | ".join(PN),"(勝率と回数。損益分岐 54.05%)")
print("== (A) 建てる時刻をずらす(ゴトー日、5 通貨、10 分の売り)")
for cond in (False,True):
    print(" ", "今の条件つき(25 分前より上げ、または前の日の株高)" if cond else "条件なし")
    for st in (40,45,50,55,60):
        o=[[0,0] for _ in range(4)]
        for d in GOT:
            s=spx_up(d)
            for p in PAIRS:
                b,c,q=at(p,d,st),at(p,d,st+10),at(p,d,st-25)
                if not (b and c and q) or s is None or (cond and not (b>q or s)): continue
                o[per(d)][0]+=1; o[per(d)][1]+=int(round(c,3)<round(b,3))
        print("    %02d:%02d → +10 分: %s"%(9+st//60,st%60,fmt(o)))
print("== (B) USDJPY の 09:30 からの平均の動き(pip、ゴトー日)")
for k in range(4):
    row=[]
    for mn in range(35,80,5):
        v=[(at("USDJPY",d,mn)-at("USDJPY",d,30))*100 for d in GOT if per(d)==k and at("USDJPY",d,mn) and at("USDJPY",d,30)]; row.append("%02d:%02d %+5.1f"%(9+mn//60,mn%60,np.mean(v)))
    print("   %-12s %s"%(PN[k],"  ".join(row)))
print("== (C) 今の形(09:55 → 10:05、条件 1 つ以上)の内訳")
T=[]
for d in GOT:
    s=spx_up(d); tr=trend(d)
    for p in PAIRS:
        b,c,q=at(p,d,55),at(p,d,65),at(p,d,30)
        if not (b and c and q) or s is None: continue
        n=int(b>q)+int(s)
        if n: T.append(dict(d=d,p=p,w=round(c,3)<round(b,3),n=n,run=(b/q-1)*1e4,s=s,up=b>q,tr=tr))
def split(name,key,order=None):
    g=collections.defaultdict(lambda:[[0,0] for _ in range(4)])
    for t in T:
        k=key(t)
        if k is None: continue
        g[k][per(t["d"])][0]+=1; g[k][per(t["d"])][1]+=int(t["w"])
    print("  ",name)
    for k in (order or sorted(g)): print("     %-22s %s"%(k,fmt(g[k])))
def kind(t):
    d=t["d"]; n=(d+dt.timedelta(days=1))
    for base in (5,10,15,20,25,30):
        x=d.day
        if x==base: return "%d 日"%base if base<30 else "月末"
    return "前倒し(土日の分)" if d.month==(d+dt.timedelta(days=3)).month or True else None
split("全体",lambda t:"全体"); split("通貨ごと",lambda t:t["p"],PAIRS)
def kind(t):
    d=t["d"]; last=(dt.date(d.year+d.month//12,d.month%12+1,1)-dt.timedelta(days=1)).day
    if d.day in (5,10,15,20,25): return "%02d 日(その日)"%d.day
    if d.day==last or (d.day>25 and d.weekday()==4 and d.day+2>=last): return "月末"
    return "前倒し(土日に当たる分)"
split("日の種類",kind); split("曜日",lambda t:"月火水木金"[t["d"].weekday()]+"曜","月火水木金" and ["月曜","火曜","水曜","木曜","金曜"])
split("条件",lambda t:"両方" if t["n"]==2 else "上げだけ" if t["up"] else "株高だけ",["両方","上げだけ","株高だけ"])
split("09:30 → 09:55 の動き",lambda t:"下げ(0 以下)" if t["run"]<=0 else "上げ 小(〜5bp)" if t["run"]<5 else "上げ 大(5bp〜)",["下げ(0 以下)","上げ 小(〜5bp)","上げ 大(5bp〜)"])
split("USDJPY の直前 20 営業日の向き",lambda t:None if not t["tr"] else "円安" if t["tr"][0] else "円高",["円安","円高"])
split("直前 20 営業日の荒さ",lambda t:None if not t["tr"] else "静か" if t["tr"][1]<V1 else "中" if t["tr"][1]<V2 else "荒い",["静か","中","荒い"])
print("== (D) ゴトー日でない平日の同じ形(09:55 → 10:05 の売り、5 通貨、条件なし)と、ゴトー日の条件なし")
for nm,ds in (("ゴトー日でない平日",[d for d in days if not L.is_gotobi(d)]),("ゴトー日",GOT)):
    o=[[0,0] for _ in range(4)]
    for d in ds:
        for p in PAIRS:
            b,c=at(p,d,55),at(p,d,65)
            if b and c: o[per(d)][0]+=1; o[per(d)][1]+=int(round(c,3)<round(b,3))
    print("   %-12s %s"%(nm,fmt(o)))
print("== (E) 資料の欠け: 2026 年のゴトー日のうち、1 分足のある日数 / 全部(月ごと)")
m=collections.defaultdict(lambda:[0,0])
for d in GOT:
    if d.year==2026: m[d.month][1]+=1; m[d.month][0]+=int(bool(at("USDJPY",d,55)))
print("   "," ".join("%d月 %d/%d"%(k,a,b) for k,(a,b) in sorted(m.items())))
Q=sys.argv[4]; T0=dt.datetime(2012,1,2); z=np.load(os.path.join(Q,"USDJPY.npz")); mid=(z["bid"]+z["ask"])/2
for nm,a in (("09:45 → 10:00",3),("10:00 → 10:15",4)):
    g=collections.defaultdict(lambda:[0,0])
    for d in GOT:
        if d<dt.date(2025,1,1) or d>dt.date(2026,12,4): continue
        i=(dt.datetime(d.year,d.month,d.day)-T0).days*96+a
        if np.isnan(mid[i]) or np.isnan(mid[i+1]): continue
        k="2025" if d.year==2025 else "26 年 %d〜%d 月"%(((d.month-1)//2)*2+1,((d.month-1)//2)*2+2); g[k][0]+=1; g[k][1]+=int(round(mid[i+1],3)<round(mid[i],3))
    print("   別の資料(15 分きざみ)USDJPY %s の売り: %s"%(nm," ".join("%s %d/%d"%(k,w,n) for k,(n,w) in sorted(g.items()))))
if len(sys.argv)>5:
    print("== (F) 本番の仲値と計算の突き合わせ(同じ日・同じ通貨)"); seen=set(); n=same=0; diffs=[]
    for r in csv.DictReader(open(sys.argv[5],encoding="utf-8-sig")):
        k=r["contract"].split("|")
        if r["status"]!="Closed" or k[2]!="15M" or r["trade_action_id"] in seen: continue
        seen.add(r["trade_action_id"]); st=dt.datetime.fromisoformat(r["start_time"].replace("Z","+00:00")); d=st.date(); p=r["asset"]; b,c=at(p,d,55),at(p,d,65); lw=float(r["income"])>float(r["amount"])
        if not (b and c): print("   %s %s 計算の値なし"%(d,p)); continue
        cw=round(c,3)<round(b,3); n+=1; same+=int(cw==lw); diffs.append(((float(r["expiration_strike"])-float(r["strike"]))-(c-b))*100)
        if cw!=lw: print("   食い違い %s %s: 本番 %s(値幅 %+.1f pip)/ 計算 %s(値幅 %+.1f pip)"%(d,p,"勝ち" if lw else "負け",(float(r["expiration_strike"])-float(r["strike"]))*100,"勝ち" if cw else "負け",(c-b)*100))
    print("   突き合わせ %d 本、勝ち負けが同じ %d 本 | 値幅の差(本番 − 計算)平均 %+.2f pip、絶対値の平均 %.2f pip"%(n,same,np.mean(diffs),np.mean(np.abs(diffs))))
print("== (G)(追加、登録の後)建てるのが 1 分ずれた場合(判定は 10:05 のまま、条件つき)")
for st in (53,54,55,56,57):
    o=[[0,0] for _ in range(4)]
    for d in GOT:
        s=spx_up(d)
        for p in PAIRS:
            b,c,q,b0=at(p,d,st,1),at(p,d,65,1),at(p,d,30),at(p,d,55)
            if not (b and c and q and b0) or s is None or not (b0>q or s): continue
            o[per(d)][0]+=1; o[per(d)][1]+=int(round(c,3)<round(b,3))
    print("    09:%02d に建てる: %s"%(st,fmt(o)))
