"""Q038: 条件が重なったときの勝率(Q036 の続き)。07:00 HIGH・円クロス 3 通貨で、当日下げ(a)・前日下落(b)・RSI<60(c)の重なりの数ごと。
使い方: python3 -I q038_overlap.py <時間足の置き場> <曜日 0..4> [建ての k(判定の何時間前。既定 23 = 07:00)]
"""
import sys,os,math
HERE=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(HERE,"q036_wed_hours.py"),encoding="utf-8").read()
K=int(sys.argv[3]) if len(sys.argv)>3 else 23
exec(src[src.index("import sys,csv"):src.index("COND=[")])
def jst(k): t=(21-k+9)%24; return "%02d:00%s"%(t,"(翌)" if 21-k+9>=24 else "")
rs=[r for r in rows if r[2]==K]
def f(s):
    if len(s)<20: return "-(%d)"%len(s)
    w=[r[3] for r in s]; a=[r[3] for r in s if r[1]<h]; b=[r[3] for r in s if r[1]>=h]; q=BE/100
    z=(sum(w)/len(w)-q)/math.sqrt(q*(1-q)/len(w))/1.41
    return "%.1f%% (前半 %.1f / 後半 %.1f) n%d z%.1f"%(100*sum(w)/len(w),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),len(w),z)
print("曜日","月火水木金"[WDAY],jst(K),"全体",f(rs))
for n in range(4): print("重なり",n,"個:",f([r for r in rs if (r[4]+r[5]+(r[6]<60))==n]))
for lab,fn in (("a 当日下げ のみ",lambda r:r[4] and not r[5] and not r[6]<60),("a+b",lambda r:r[4] and r[5]),("a+c",lambda r:r[4] and r[6]<60),("b+c",lambda r:r[5] and r[6]<60),("a+b+c",lambda r:r[4] and r[5] and r[6]<60),("a あり・b なし",lambda r:r[4] and not r[5]),("a なし",lambda r:not r[4])):
    print(" ",lab,f([r for r in rs if fn(r)]))
