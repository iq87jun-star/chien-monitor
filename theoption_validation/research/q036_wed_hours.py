"""Q036: 水曜の商品(水 07:00 〜 木 05:00 JST に建て、木 06:00 JST 判定の 23H HIGH)で、建てる時刻 × 条件の勝率。円クロス 3 通貨。
条件(固定): なし / 当日下げ(建値 < 直前の NY 終値) / 前日下落(直前の NY 終値 < その前) / RSI(14)<60。
時刻 23 × 条件 4 × (3 通貨合算 + 通貨別 3)= 368 通りを見るので、基準は「全体・前半・後半とも 54.28% 超、z 3.5 以上(合算は連動で 1.41 で割る)、隣の時刻も合格線超」。
比較のため他の曜日も同じ計算を出す(水曜だけの現象か、全曜日の現象かを分ける)。
使い方: python3 -I q036_wed_hours.py <時間足の置き場> [曜日番号 0=月..4=金 既定 2]
"""
import sys,csv,gzip,datetime as dt,math,bisect
H=sys.argv[1]; WDAY=int(sys.argv[2]) if len(sys.argv)>2 else 2; BE=100/1.95; h="2021-11-01"
def rd(f): return {dt.datetime.strptime(r["timestamp"],"%Y-%m-%d %H:%M:%S"):float(r["open"]) for r in csv.DictReader(gzip.open(f,"rt")) if float(r["volume"])>0}
rows=[]  # pair,date,k,win,down_today,down_prev,rsi
for p in ("EURJPY","AUDJPY","NZDJPY"):
    b=rd(f"{H}/{p}.csv.gz"); a=rd(f"{H}/{p}_ask.csv.gz"); px={k:(b[k]+a[k])/2 for k in b if k in a}
    ks=sorted(k for k in px if k.hour==21 and k.weekday()<5); cl=[px[k] for k in ks]; idx={k:i for i,k in enumerate(ks)}
    rsi=[None]*len(cl); ag=al=0
    for i in range(1,len(cl)):
        ch=cl[i]-cl[i-1]; g=max(ch,0); l=max(-ch,0)
        if i<14: ag+=g; al+=l; continue
        if i==14: ag=(ag+g)/14; al=(al+l)/14
        else: ag=(ag*13+g)/14; al=(al*13+l)/14
        rsi[i]=100-100/(1+ag/al) if al>0 else 100
    for i in range(20,len(ks)):
        x=ks[i]
        if x.weekday()!=WDAY or (x-ks[i-1]).days>3 or rsi[i-1] is None: continue
        for k in range(1,24):
            e=x-dt.timedelta(hours=k)
            if e in px: rows.append((p,str(x.date()),k,px[x]>px[e],px[e]<cl[i-1],cl[i-1]<cl[i-2],rsi[i-1]))
COND=[("なし",lambda r:True),("当日下げ",lambda r:r[4]),("前日下落",lambda r:r[5]),("RSI<60",lambda r:r[6]<60)]
def cell(s,adj):
    if len(s)<60: return None
    w=[r[3] for r in s]; a=[r[3] for r in s if r[1]<h]; b=[r[3] for r in s if r[1]>=h]
    if len(a)<25 or len(b)<25: return None
    q=BE/100; z=(sum(w)/len(w)-q)/math.sqrt(q*(1-q)/len(w))/adj
    return 100*sum(w)/len(w),100*sum(a)/len(a),100*sum(b)/len(b),z,len(w)
def jst(k): t=(21-k+9)%24; return "%02d:00%s"%(t,"(翌)" if 21-k+9>=24 else "")
print("曜日","月火水木金"[WDAY],"の商品(判定は翌 06:00 JST)。3 通貨合算: 勝率(全体/前半/後半) z")
print("建て JST".ljust(10),*[c[0].center(28) for c in COND])
grid={}
for k in range(23,0,-1):
    line=[jst(k).ljust(10)]
    for cn,cf in COND:
        c=cell([r for r in rows if r[2]==k and cf(r)],1.41); grid[(k,cn)]=c
        line.append(("%.1f/%.1f/%.1f z%.1f n%d"%c if c else "-").center(28))
    print(*line)
print("\n基準を満たすセル(隣の時刻も合格線超)")
hit=0
for scope in ("ALL","EURJPY","AUDJPY","NZDJPY"):
    for cn,cf in COND:
        res={k:cell([r for r in rows if r[2]==k and cf(r) and (scope=="ALL" or r[0]==scope)],1.41 if scope=="ALL" else 1.0) for k in range(1,24)}
        for k,c in res.items():
            if c and min(c[:3])>54.28 and c[3]>=3.5:
                nb=[res.get(k-1),res.get(k+1)]
                if any(n and n[0]>54.28 for n in nb): hit+=1; print(scope,cn,jst(k),"%.1f/%.1f/%.1f z%.2f n%d"%c)
print("該当",hit)
