"""Q063: USDJPY 02:00(直前 4 時間に下げた日だけ HIGH)の横展開 — 建てる時刻を 1 日じゅう動かす。ユーザー「USDJPY2:00 こちらを横展開できませんか。Nと勝率を両立しているので」。
USDJPY、23H 商品(判定 06:00 JST = 21:00 UTC)。建て = 判定の k 時間前(k = 1〜23)。条件 = 建ての前 4 時間に下げた → HIGH。逆(上げた → LOW)も出す。火〜金の商品(UTC 月〜木の 21:00 判定)と月曜の商品を分ける。
Dukascopy 時間足の中値(bid と ask の平均、2016-12〜2026-08)。通貨の横展開(他の円クロス・円以外)は Q050・Q054 で実施済み。
事前登録: 23 時刻 × 2 向きを見るので、全体・前半・後半とも合格線 54.28% 超、z 3.5 以上、隣の時刻も合格線超。合格した時刻は、現行 + USDJPY 02:00 に基準額 5,000 を足して DD を揃えた月平均が 3% 以上増えるかを見る(同じ日の重ね掛けの確認)。
使い方: python3 -I q063_usdjpy_hours.py <bid の時間足> <ask の時間足>
"""
import sys,os,csv,gzip,datetime as dt,math,collections
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
def rd(f): return {dt.datetime.strptime(r["timestamp"][:19],"%Y-%m-%d %H:%M:%S"):float(r["open"]) for r in csv.DictReader(gzip.open(f,"rt")) if float(r["volume"])>0}
B=rd(sys.argv[1]); A=rd(sys.argv[2]); M={k:(B[k]+A[k])/2 for k in B if k in A}; BE=1/1.95; h="2021-12"
def jst(k): t=(21-k+9)%24; return "%02d:00"%t
res={}   # (k, dir) -> list of (date_of_judge, win)
d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:   # 月〜木(UTC)の 21:00 判定 = 火〜金の商品
        x=dt.datetime(d.year,d.month,d.day,21); j=M.get(x)
        if j:
            for k in range(1,24):
                e=x-dt.timedelta(hours=k); p=M.get(e); q=M.get(e-dt.timedelta(hours=4))
                if p and q and p!=q and j!=p:
                    if p<q: res.setdefault((k,"下げ→HIGH"),[]).append((str(d),j>p))
                    else: res.setdefault((k,"上げ→LOW"),[]).append((str(d),j<p))
    d+=dt.timedelta(days=1)
def st(v):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]
    z=(sum(w)/len(w)-BE)/math.sqrt(BE*(1-BE)/len(w)); return 100*sum(w)/len(w),100*sum(a)/len(a),100*sum(b)/len(b),z,len(w)
print("USDJPY・火〜金の商品。勝率(前半/後半) z n")
print("建て JST".ljust(8),"直前 4 時間に下げ → HIGH".ljust(36),"直前 4 時間に上げ → LOW")
S={}
for k in range(23,0,-1):
    a=st(res[(k,"下げ→HIGH")]); b=st(res[(k,"上げ→LOW")]); S[k]=a
    print((jst(k)+("(翌)" if 21-k+9>=24 else "")).ljust(10),("%.1f (%.1f/%.1f) z%.1f n%d"%a).ljust(36),"%.1f (%.1f/%.1f) z%.1f n%d"%b)
ok=[k for k in S if min(S[k][:3])>54.28 and S[k][3]>=3.5 and any(kk in S and S[kk][0]>54.28 for kk in (k-1,k+1))]
print("基準を満たす時刻:",[jst(k) for k in sorted(ok,reverse=True)])
rows,me=pf.load()
def ser(ks,stake=5000):
    ex=collections.defaultdict(float)
    for k in ks:
        for dd,w in res[(k,"下げ→HIGH")]:
            x=dt.datetime.fromisoformat(dd+" 21:00:00")-dt.timedelta(hours=k)+dt.timedelta(hours=9); ex[str(x.date())]+=stake*0.95 if w else -stake
    return ex
def stats(ex): return pf.stats(pf.series(rows,me,sizing=True,extra=ex),1,"2016-12","2026-09")
base=stats(ser([4])); print("\n基準(現行 + USDJPY 02:00、〜2026-08): 月 %d DD %d"%(base["月平均"],base["最大DD"]))
for ks,name in [([4,k],"+ %s"%jst(k)) for k in sorted(set(ok)-{4},reverse=True)]+[([k],"02:00 の代わりに %s"%jst(k)) for k in sorted(set(ok)-{4},reverse=True)]:
    t=stats(ser(ks)); print(name.ljust(22),"月 %d DD %d 最悪月 %d → DD を揃えた月平均 %+.1f%%"%(t["月平均"],t["最大DD"],t["最悪月"],100*(t["月平均"]*base["最大DD"]/t["最大DD"]/base["月平均"]-1)))
# 同じ日の一致
m4=dict(res[(4,"下げ→HIGH")])
for k in sorted(set(ok)-{4},reverse=True):
    mk=dict(res[(k,"下げ→HIGH")]); both=[d_ for d_ in mk if d_ in m4]
    print("%s と 02:00: 同じ日に両方発注 %d 日(%s の %.0f%%)、勝ち負けの一致 %.0f%%"%(jst(k),len(both),jst(k),100*len(both)/len(mk),100*sum(mk[d_]==m4[d_] for d_ in both)/max(1,len(both))))
print("\n組み合わせ(現行 + USDJPY 02:00 に足す。各 基準額 5,000)")
for ks,name in (([4,1],"+ 05:00"),([4,6],"+ 00:00"),([4,2],"+ 04:00"),([4,1,6],"+ 00:00 と 05:00"),([4,1,2,6],"+ 00:00・04:00・05:00"),([4,1,2,3,5,6],"+ 00:00〜05:00 の全部")):   # k = 判定の何時間前(05:00 = 1、04:00 = 2、00:00 = 6)
    t=stats(ser(ks)); print(name.ljust(24),"月 %d DD %d 最悪月 %d → DD を揃えた月平均 %+.1f%%"%(t["月平均"],t["最大DD"],t["最悪月"],100*(t["月平均"]*base["最大DD"]/t["最大DD"]/base["月平均"]-1)))
    for lo,hi,lab in (("2016-12","2021-12","前半"),("2021-12","2026-09","後半")):
        a=pf.stats(pf.series(rows,me,sizing=True,extra=ser(ks)),1,lo,hi); b0=pf.stats(pf.series(rows,me,sizing=True,extra=ser([4])),1,lo,hi)
        print("     ",lab,"効率 %.3f(基準 %.3f)"%(a["月平均"]/a["最大DD"],b0["月平均"]/b0["最大DD"]),end="")
    print()
