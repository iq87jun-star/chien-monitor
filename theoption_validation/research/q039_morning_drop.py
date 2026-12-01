"""Q039(Q037 の横展開): 「07:00 JST に建てる 23H。06:00(NY 終値の判定時刻)→ 07:00 に下げていれば HIGH / 上げていれば LOW」を、全曜日・11 通貨で。
FXCM 1 分足の中値。基準値 R = 20:59 UTC の終値(= 06:00 JST の判定値)、建て E = 22:00 UTC の始値(22:00〜22:05 の最初の足)、判定 J = 翌日 20:59 UTC の終値。
合成: AUDJPY = AUDUSD×USDJPY、CHFJPY = USDJPY÷USDCHF、CADJPY = USDJPY÷USDCAD、EURGBP = EURUSD÷GBPUSD。月曜(週末またぎ)は別枠。
事前登録: 水曜 × 円クロスで見えた形が (1) 他の曜日 (2) 他の通貨 (3) 逆向き(上げ → LOW)でも前半・後半とも合格線 54.28% を超えるか。z は損益分岐 51.28% に対して、同じ日の連動で 1.41 で割る。
使い方: python3 -I q039_morning_drop.py <FXCM の置き場> <キャッシュ.json>
"""
import sys,os,csv,gzip,glob,json,datetime as dt,math,collections
F,CACHE=sys.argv[1],sys.argv[2]; BE=100/1.95; h="2021-11-01"
BASE=("USDJPY","EURJPY","GBPJPY","AUDUSD","EURUSD","GBPUSD","USDCHF","USDCAD")
if os.path.exists(CACHE): RAW=json.load(open(CACHE))
else:
    RAW={}
    for b in BASE:
        m={}
        for f in glob.glob(f"{F}/{b}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(f,"rt")):
                    t=r[0][11:16]
                    if t[:2]=="20" and t[3:]>="50": m[r[0][:16]]=(float(r[4])+float(r[8]))/2      # 終値の中値
                    elif t[:2]=="22" and t[3:]<="05": m[r[0][:16]]=(float(r[1])+float(r[5]))/2    # 始値の中値
            except Exception: pass
        RAW[b]=m
    json.dump(RAW,open(CACHE,"w"))
def pts(b):
    R={};E={}
    for ts,v in RAW[b].items():
        d=ts[6:10]+"-"+ts[:2]+"-"+ts[3:5]; mm=ts[11:16]
        if mm[:2]=="20":
            if d not in R or mm>R[d][0]: R[d]=(mm,v)
        else:
            if d not in E or mm<E[d][0]: E[d]=(mm,v)
    return {d:v for d,(m,v) in R.items() if m>="20:55"},{d:v for d,(m,v) in E.items()}
P={b:pts(b) for b in BASE}
def syn(a,b,op):
    out=[]
    for i in (0,1):
        A,B=P[a][i],P[b][i]; out.append({d:(A[d]*B[d] if op=="*" else A[d]/B[d]) for d in A if d in B})
    return tuple(out)
P["AUDJPY"]=syn("AUDUSD","USDJPY","*"); P["CHFJPY"]=syn("USDJPY","USDCHF","/"); P["CADJPY"]=syn("USDJPY","USDCAD","/"); P["EURGBP"]=syn("EURUSD","GBPUSD","/")
rows=[]  # pair, entry JST date, JST weekday, down?, high_win, summer?
for p,(R,E) in P.items():
    for d,e in E.items():
        D=dt.date.fromisoformat(d); nx=D+dt.timedelta(days=1); j=R.get(str(nx)); r=R.get(d)
        if j is None or r is None or e==r or j==e: continue
        us_dst = (D>=dt.date(D.year,3,8)+dt.timedelta(days=(6-dt.date(D.year,3,8).weekday())%7)) and (D<dt.date(D.year,11,1)+dt.timedelta(days=(6-dt.date(D.year,11,1).weekday())%7))
        rows.append((p,str(nx),nx.weekday(),e<r,j>e,us_dst))
def st(s,win):
    if len(s)<40: return "-(%d)"%len(s)
    w=[win(r) for r in s]; a=[win(r) for r in s if r[1]<h]; b=[win(r) for r in s if r[1]>=h]; q=BE/100
    z=(sum(w)/len(w)-q)/math.sqrt(q*(1-q)/len(w))/1.41; ok=min(100*sum(w)/len(w),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)))>54.28 and z>=3
    return "%.1f(%.1f/%.1f) n%d z%.1f%s"%(100*sum(w)/len(w),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),len(w),z,"★" if ok else "")
HI=lambda r:r[4]; LO=lambda r:not r[4]
JPY=("USDJPY","EURJPY","GBPJPY","AUDJPY","CHFJPY","CADJPY"); OTH=("EURUSD","GBPUSD","AUDUSD","USDCHF","USDCAD","EURGBP")
print("== 曜日別(建ての JST 曜日)。下げ → HIGH / 上げ → LOW。勝率(前半/後半)")
for name,ps in (("円クロス 6 通貨",JPY),("非円 6 通貨",OTH)):
    for wd in range(1,5):
        s=[r for r in rows if r[0] in ps and r[2]==wd]
        print(name,"火水木金"[wd-1],"| 下げ→HIGH",st([r for r in s if r[3]],HI),"| 上げ→LOW",st([r for r in s if not r[3]],LO),"| 条件なし HIGH",st(s,HI))
print("\n== 水曜・通貨別")
for p in JPY+OTH:
    s=[r for r in rows if r[0]==p and r[2]==2]; print(p,"| 下げ→HIGH",st([r for r in s if r[3]],HI),"| 上げ→LOW",st([r for r in s if not r[3]],LO))
print("\n== 火〜金・通貨別")
for p in JPY+OTH:
    s=[r for r in rows if r[0]==p and 1<=r[2]<=4]; print(p,"| 下げ→HIGH",st([r for r in s if r[3]],HI),"| 上げ→LOW",st([r for r in s if not r[3]],LO))
print("\n== 水曜・円クロス: 米国の夏時間 / 冬時間(冬は 06:00〜07:00 JST が NY の最後の 1 時間)")
for lab,f in (("夏",True),("冬",False)):
    s=[r for r in rows if r[0] in JPY and r[2]==2 and r[5]==f]; print(lab,"| 下げ→HIGH",st([r for r in s if r[3]],HI),"| 上げ→LOW",st([r for r in s if not r[3]],LO))
print("\n== 日単位(同じ日の通貨をまとめて 1 件。円クロスで下げた通貨の HIGH の勝率の日平均)")
import statistics
for wd in range(1,5):
    by=collections.defaultdict(list)
    for r in rows:
        if r[0] in JPY and r[2]==wd and r[3]: by[r[1]].append(r[4])
    x=[100*sum(v)/len(v) for v in by.values()]; a=[100*sum(v)/len(v) for d,v in by.items() if d<h]; b=[100*sum(v)/len(v) for d,v in by.items() if d>=h]
    se=statistics.stdev(x)/len(x)**.5
    print("火水木金"[wd-1],"日数",len(x),"日平均 %.1f se %.1f t(対 51.28) %.2f | 前半 %.1f 後半 %.1f"%(statistics.mean(x),se,(statistics.mean(x)-BE)/se,statistics.mean(a),statistics.mean(b)))
    if wd==2:
        for y in range(2016,2027):
            v=[w for d,ws in by.items() if d[:4]==str(y) for w in ws]
            if v: print("   ",y,len(v),"%.0f%%"%(100*sum(v)/len(v)),end="")
        print()
