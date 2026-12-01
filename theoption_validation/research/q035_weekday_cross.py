"""Q035: 月曜以外の曜日の 07:00 HIGH(23H、円クロス 3 通貨)は単独では不合格。既に確かめた条件を掛け合わせると合格線を超えるか。
建て = JST 07:00(前日 22:00 UTC の時間足始値の中値)、判定 = 翌 06:00(21:00 UTC)。同値は負け。
事前登録の条件(既存の原理から。結果を見る前に固定):
  A 前日が下落(直前の NY 終値 < その前の NY 終値。P2)   B RSI(14) < 60(Q032)   C A かつ B   D RSI(14) < 30(追補の RSI 候補)
基準: 条件つきの勝率が全体・前半・後半とも合格線 54.28% 超、損益分岐 51.28% に対する z 3.0 以上(同じ日の 3 本の連動で 1.41 で割る)、条件なしより 3pt 以上高い。
使い方: python3 -I q035_weekday_cross.py <時間足の置き場>
"""
import sys,csv,gzip,datetime as dt,math,bisect
H=sys.argv[1]; BE=100/1.95; WD="月火水木金"
def rd(f): return {dt.datetime.strptime(r["timestamp"],"%Y-%m-%d %H:%M:%S"):float(r["open"]) for r in csv.DictReader(gzip.open(f,"rt")) if float(r["volume"])>0}
rows=[]
for p in ("EURJPY","AUDJPY","NZDJPY"):
    b=rd(f"{H}/{p}.csv.gz"); a=rd(f"{H}/{p}_ask.csv.gz"); px={k:(b[k]+a[k])/2 for k in b if k in a}
    ks=sorted(k for k in px if k.hour==21 and k.weekday()<5); cl=[px[k] for k in ks]
    rsi=[None]*len(cl); ag=al=0
    for i in range(1,len(cl)):
        ch=cl[i]-cl[i-1]; g=max(ch,0); l=max(-ch,0)
        if i<14: ag+=g; al+=l; continue
        if i==14: ag=(ag+g)/14; al=(al+l)/14
        else: ag=(ag*13+g)/14; al=(al*13+l)/14
        rsi[i]=100-100/(1+ag/al) if al>0 else 100
    d=dt.date(2016,12,1)
    while d<=dt.date(2026,8,28):
        if d.weekday()<5:
            e=dt.datetime(d.year,d.month,d.day)-dt.timedelta(hours=2); x=dt.datetime(d.year,d.month,d.day,21)
            k=bisect.bisect_right(ks,e)-1
            if e in px and x in px and k>=1 and rsi[k] is not None and (e-ks[k]).days<=3:
                rows.append((p,str(d),d.weekday(),px[x]>px[e],cl[k]<cl[k-1],rsi[k]))
        d+=dt.timedelta(days=1)
COND={"条件なし":lambda r:True,"A 前日下落":lambda r:r[4],"B RSI<60":lambda r:r[5]<60,"C 前日下落かつRSI<60":lambda r:r[4] and r[5]<60,"D RSI<30":lambda r:r[5]<30}
h="2021-11-01"
def st(x): return (100*sum(x)/len(x) if x else float("nan"))
print("曜日".ljust(4),"条件".ljust(16),"n".rjust(5),"全体".rjust(6),"前半".rjust(6),"後半".rjust(6),"z".rjust(6))
for wd in (0,1,2,3,4,None):
    for cn,cf in COND.items():
        s=[r for r in rows if (wd is None and r[2]>0 or r[2]==wd) and cf(r)]
        if len(s)<30: print((WD[wd] if wd is not None else "火〜金"),cn,"本数不足",len(s)); continue
        w=[r[3] for r in s]; a=[r[3] for r in s if r[1]<h]; b=[r[3] for r in s if r[1]>=h]
        z=(sum(w)/len(w)-BE/100)/math.sqrt(BE/100*(1-BE/100)/len(w))/1.41
        ok=st(w)>54.28 and st(a)>54.28 and st(b)>54.28 and z>=3
        print((WD[wd] if wd is not None else "火〜金").ljust(4),cn.ljust(16),str(len(w)).rjust(5),("%.1f"%st(w)).rjust(6),("%.1f"%st(a)).rjust(6),("%.1f"%st(b)).rjust(6),("%.2f"%z).rjust(6),"★" if ok else "")
print("\n通貨別(火〜金、条件 A / C)")
for p in ("EURJPY","AUDJPY","NZDJPY"):
    for cn in ("条件なし","A 前日下落","C 前日下落かつRSI<60"):
        s=[r for r in rows if r[0]==p and r[2]>0 and COND[cn](r)]; print(p,cn,len(s),"%.1f"%st([r[3] for r in s]),"前半 %.1f 後半 %.1f"%(st([r[3] for r in s if r[1]<h]),st([r[3] for r in s if r[1]>=h])))
