"""Q075: 仲値(ゴトー日 09:55 LOW → 10:05)に AUDJPY を足す。FXCM 1 分足の中値(AUDUSD × USDJPY)。既存 5 本と同じ日。
照合: 同じ読み方で USDJPY を出し、取引記録(trades_nakane_10y.json)と一致するかを見る。
事前登録: 全体・前半・後半とも 57.05% 超、日数ベース z ≥ 2.5、年度別 7/10 → v1.32 の形に基準額 7,000 で足して DD を揃えた月平均 +3% 以上・前半後半とも効率が上がること。
使い方: python3 -I q075_nakane_audjpy.py <FXCM の置き場> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
HERE=os.path.dirname(os.path.abspath(__file__)); F,CACHE=sys.argv[1:3]; BE=1/1.85
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={}
    for p in ("USDJPY","AUDUSD"):
        m={}
        for f in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(f,"rt")):
                    if r[0][11:16] in ("00:30","00:55","01:05"): m[r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
        X[p]=m
    json.dump(X,open(CACHE,"w"))
rows=json.load(open(f"{HERE}/data/trades_nakane_10y.json")); U={r[1]:r for r in rows if r[0]=="USDJPY_NK"}
byday=collections.defaultdict(dict)
for r in rows: byday[r[1]][r[0]]=r[2]
def px(p,d,hm):
    k=dt.date.fromisoformat(d).strftime("%m/%d/%Y")+" "+hm
    if p=="AUDJPY":
        a=X["AUDUSD"].get(k); u=X["USDJPY"].get(k); return a*u if a and u else None
    return X[p].get(k)
T=[]; chk=[0,0]
for d,r in sorted(U.items()):
    e=px("USDJPY",d,"00:55"); j=px("USDJPY",d,"01:05")
    if e and j and e!=j: chk[0]+=((j<e)==r[2]); chk[1]+=1
    e=px("AUDJPY",d,"00:55"); j=px("AUDJPY",d,"01:05"); q=px("AUDJPY",d,"00:30")
    if e and j and e!=j: T.append((d,j<e,r[3],(e>q) if q else None))
print("照合(USDJPY をこの読み方で出して記録と一致): %d / %d"%tuple(chk))
h="2021-12"
def wr(v): return "%.1f%%(%d)"%(100*sum(v)/len(v),len(v)) if v else "-"
w=[t[1] for t in T]; n=len(w); z=(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n)
yrs=collections.defaultdict(list)
for t in T: yrs[t[0][:4]].append(t[1])
print("AUDJPY 仲値 LOW: 全体",wr(w),"前半",wr([t[1] for t in T if t[0]<h]),"後半",wr([t[1] for t in T if t[0]>=h]),"z %.2f"%z,"| 損益分岐 54.05 / 合格線 57.05")
print("年別:"," ".join("%s %.0f"%(y,100*sum(v)/len(v)) for y,v in sorted(yrs.items())),"| 損益分岐超の年 %d/10"%sum(sum(v)/len(v)>BE for y,v in yrs.items() if "2017"<=y<="2026"))
print("直前に上げた日",wr([t[1] for t in T if t[3]]),"/ 上げなかった日",wr([t[1] for t in T if t[3] is False]))
for leg in ("USDJPY_NK","EURJPY_NK","GBPJPY_NK","CHFJPY_NK","CADJPY_NK"):
    both=[(t[1],byday[t[0]][leg]) for t in T if leg in byday[t[0]]]; print("  %s との一致 %.0f%%(%s の勝率 %.1f%%)"%(leg,100*sum(a==b for a,b in both)/len(both),leg,100*sum(b for a,b in both)/len(both)))
# 配分: v1.32 の形(full_form_v132.py の build)に AUDJPY_NK を足す。引数 3〜8 = full_form_v132.py と同じ 6 つ
if len(sys.argv)>3:
    src=open(os.path.join(HERE,"full_form_v132.py"),encoding="utf-8").read(); sys.argv=[sys.argv[0]]+sys.argv[3:]
    g={}; exec(src[:src.index("base=build()")],g); pf=g["pf"]
    def stats(day,sc=1.67,lo="2016-12",hi="2026-09"): return pf.stats(day,sc,lo,hi)
    kw=dict(tier3=True,early=True,chf=15000)
    for eb,lab in ((True,"4 秒早い開始の上乗せあり"),(False,"上乗せなし")):
        kw["early"]=eb; n0=len(g["rows"]); b=stats(g["build"](**kw)); b1=stats(g["build"](**kw),1.67,"2016-12","2021-12"); b2=stats(g["build"](**kw),1.67,"2021-12","2026-09")
        g["rows"].extend([["AUDJPY_NK",t[0],t[1],t[2],1.85,t[3]] for t in T if t[0]<="2026-08-31"])
        dy=g["build"](**kw); a=stats(dy); a1=stats(dy,1.67,"2016-12","2021-12"); a2=stats(dy,1.67,"2021-12","2026-09"); del g["rows"][n0:]
        print("%s: v1.32 月 %d DD %d 最悪月 %d → + AUDJPY 仲値 月 %d DD %d 最悪月 %d マイナス月 %d | DD を揃えた月平均 %+.1f%% | 効率 前半 %.3f→%.3f 後半 %.3f→%.3f"%(lab,b["月平均"],b["最大DD"],b["最悪月"],a["月平均"],a["最大DD"],a["最悪月"],a["マイナス月"],100*(a["月平均"]/a["最大DD"]/(b["月平均"]/b["最大DD"])-1),b1["月平均"]/b1["最大DD"],a1["月平均"]/a1["最大DD"],b2["月平均"]/b2["最大DD"],a2["月平均"]/a2["最大DD"]))
