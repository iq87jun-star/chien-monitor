"""Q044: 脚ごとの配分(基準額)の見直し。1 グループずつ賭け金を 0〜2 倍にして、最大DD を現行に揃えた月平均が全体・前半・後半で上がるかを見る。
グループ: 月曜 3 本 / 仲値 5 本 / EURGBP 23:00 / AUDJPY 02:00 / 月末脚。data/ の 10 年の取引(強弱込み)。
使い方: python3 -I q044_leg_weights.py
"""
import sys,os,collections
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
rows,me=pf.load()
G={"月曜 3 本":lambda i:i.endswith("_N6"),"仲値 5 本":lambda i:i.endswith("_NK"),"EURGBP 23:00":lambda i:i=="EURGBP_N6L","AUDJPY 02:00":lambda i:i=="AUDJPY_02"}
def build(w):
    rr=[(i,d,win,st*next((w.get(g,1) for g,f in G.items() if f(i)),1),po,c) for i,d,win,st,po,c in rows]
    return pf.series(rr,me,sizing=True,me_stake=10000*w.get("月末脚",1))
def score(day):
    a=pf.stats(day); h1=pf.stats(day,1,"2016-12","2021-12"); h2=pf.stats(day,1,"2021-12","2026-12")
    return a,h1,h2
base=score(build({})); B=base[0]["最大DD"]
def line(name,w):
    a,h1,h2=score(build(w)); sc=B/a["最大DD"]
    print(name.ljust(26),"月 %7d DD %7d 最悪月 %8d | DD を揃えた月平均 %7d(前半の効率 %.3f 後半 %.3f)"%(a["月平均"],a["最大DD"],a["最悪月"],a["月平均"]*sc,h1["月平均"]/h1["最大DD"],h2["月平均"]/h2["最大DD"]))
line("現行",{})
for g in list(G)+["月末脚"]:
    for m in (0,0.5,1.5,2.0): line(f"{g} ×{m}",{g:m})
print("\n組み合わせ(1 つずつの結果から、事前に決めた向きだけ)")
for m in (2.5,3.0,4.0): line(f"月末脚 ×{m}",{"月末脚":m})
line("月末脚 ×2 + EURGBP ×0.5",{"月末脚":2,"EURGBP 23:00":0.5})
m=[r for r in me]; print("月末脚の本数",len(m),"勝率 %.1f"%(100*sum(r[2] for r in m)/len(m)),"前半 %.1f 後半 %.1f"%(100*sum(r[2] for r in m if r[1]<"2021-12")/max(1,sum(1 for r in m if r[1]<"2021-12")),100*sum(r[2] for r in m if r[1]>="2021-12")/max(1,sum(1 for r in m if r[1]>="2021-12"))),"日数",len({r[1] for r in m}))
by=collections.defaultdict(list)
for r in m: by[r[1][:4]].append(r[2])
print("年別",{y:"%d/%d"%(sum(v),len(v)) for y,v in sorted(by.items())})
