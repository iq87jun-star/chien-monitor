"""Q031: 既存の夜間の脚 × 日足 RSI(14) の掛け合わせ。RSI は建てる前の最後の NY 終値(21:00 UTC)まで。
事前登録: HIGH の脚は RSI が低いほど、LOW の脚(EURGBP)は高いほど勝つはず(P2)。帯 = 40 未満 / 40〜60 / 60 以上。
基準: 両端の差 5pt 以上・z 2.5 以上・前半 / 後半で同じ向き。既存の強弱の条件との 2×2 も出す。
使い方: python3 -I q031_rsi_cross.py <時間足の置き場({PAIR}.csv.gz)>
"""
import sys,os,csv,gzip,json,datetime as dt,bisect,collections,math
H=sys.argv[1]; D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data")
PAIR={"EURJPY_N6":"EURJPY","AUDJPY_N6":"AUDJPY","NZDJPY_N6":"NZDJPY","EURGBP_N6L":"EURGBP","AUDJPY_02":"AUDJPY"}
ENT={"EURJPY_N6":-2,"AUDJPY_N6":-2,"NZDJPY_N6":-2,"EURGBP_N6L":14,"AUDJPY_02":-7}  # 建ての UTC 時(JST 日付の 0 時 UTC からの時間)
def rsi_series(p):
    ks=[];cl=[]
    for r in csv.DictReader(gzip.open(f"{H}/{p}.csv.gz","rt")):
        if r["timestamp"][11:13]=="21":
            k=dt.datetime.strptime(r["timestamp"],"%Y-%m-%d %H:%M:%S")
            if k.weekday()<5 and float(r["volume"])>0: ks.append(k); cl.append(float(r["open"]))
    out=[None]*len(cl); ag=al=None
    for i in range(1,len(cl)):
        ch=cl[i]-cl[i-1]; g=max(ch,0); l=max(-ch,0)
        if i<14: ag=(ag or 0)+g; al=(al or 0)+l; continue
        if i==14: ag=(ag+g)/14; al=(al+l)/14
        else: ag=(ag*13+g)/14; al=(al*13+l)/14
        out[i]=100-100/(1+ag/al) if al>0 else 100
    return ks,out
RS={p:rsi_series(p) for p in set(PAIR.values())}
rows=[]
for i,d,w,st,po,c in json.load(open(f"{D}/trades_night_10y.json")):
    e=dt.datetime.fromisoformat(d)+dt.timedelta(hours=ENT[i]); ks,rv=RS[PAIR[i]]
    k=bisect.bisect_right(ks,e)-1
    if k<0 or rv[k] is None or (e-ks[k]).days>4: continue
    rows.append((i,d,w,c,rv[k]))
def wr(x): return (100*sum(x)/len(x),len(x)) if x else (float("nan"),0)
def band(r,hi_leg): return 0 if r<40 else 1 if r<60 else 2
def z(a,b):
    if not a or not b: return 0
    p1,p2=sum(a)/len(a),sum(b)/len(b); p=(sum(a)+sum(b))/(len(a)+len(b)); se=math.sqrt(p*(1-p)*(1/len(a)+1/len(b))); return (p1-p2)/se if se else 0
groups=[("月曜 3 本(HIGH)",("EURJPY_N6","AUDJPY_N6","NZDJPY_N6")),("AUDJPY 02:00(HIGH)",("AUDJPY_02",)),("EURGBP 23:00(LOW)",("EURGBP_N6L",))]
for name,ids in groups:
    rs=sorted([r for r in rows if r[0] in ids],key=lambda r:r[1]); h=rs[len(rs)//2][1]
    print("\n==",name,"n",len(rs),"期間",rs[0][1],"〜",rs[-1][1])
    for lab,sub in (("全体",rs),("前半",[r for r in rs if r[1]<h]),("後半",[r for r in rs if r[1]>=h])):
        b=[[r[2] for r in sub if band(r[4],0)==k] for k in range(3)]
        print(lab,"RSI<40 %.1f(%d) / 40-60 %.1f(%d) / >=60 %.1f(%d)  z(低−高) %.2f"%(*wr(b[0]),*wr(b[1]),*wr(b[2]),z(b[0],b[2])))
    print("既存の条件 × RSI(勝率 / 本数)")
    for cv,cl in ((True,"条件あり"),(False,"条件なし")):
        b=[[r[2] for r in rs if r[3] is cv and band(r[4],0)==k] for k in range(3)]
        print(" ",cl,"RSI<40 %.1f(%d) / 40-60 %.1f(%d) / >=60 %.1f(%d)"%(*wr(b[0]),*wr(b[1]),*wr(b[2])))
    if len(ids)>1:
        for i in ids:
            b=[[r[2] for r in rs if r[0]==i and band(r[4],0)==k] for k in range(3)]
            print(" ",i,"RSI<40 %.1f(%d) / 40-60 %.1f(%d) / >=60 %.1f(%d)"%(*wr(b[0]),*wr(b[1]),*wr(b[2])))
