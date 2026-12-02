"""Q067: 国内の登録業者の回号(公式の時刻表、2026-12-02 取得)で「直前 4 時間に下げた → 上がる」を検証する。ユーザー「手動出来る業者で…安全性もあれば」「進めてください」。
回号の開始時に、開始値(= 現在値に最も近い権利行使価格とみなす)の「以上」を買い、判定時刻の値が開始値より上なら勝ち(同値は負けに数える)。
  IG 証券 2 時間: 1 日 12 回。冬 1:00→3:00、3:00→5:00 … 23:00→翌1:00 JST(米国の夏時間は 1 時間早い)= NY 時間で固定。
  楽天 らくオプ: 2 時間 × 10 回。冬 9:20→11:20 … 翌3:20→5:20 JST(夏は 1 時間早い)。
  GMO クリック 外為オプション: 3 時間 × 10 回。8:00→11:00、10:00→13:00 … 翌2:00→5:00 JST(夏時間の記載なし = JST 固定とみなす)。
通貨: USDJPY・EURJPY・GBPJPY・AUDJPY(国内 3 社の共通の円ペア)。FXCM 1 分足の中値、火〜土の朝まで(月曜早朝は除く)。
費用: 国内は「1 口 1,000 円の受け取り・購入価格が変動」。現在値の口の購入価格を 520〜540 円と仮定すると損益分岐は 52〜54%。
事前登録: 条件つき(直前 4 時間に下げ)の勝率が全体・前半・後半とも 56% 以上、損益分岐 53% に対する z 3.5 以上(回号 × 通貨で約 130 通りを見るため)。
使い方: python3 -I q067_domestic_rounds.py <FXCM の置き場> <キャッシュ.json>
"""
import sys,os,csv,gzip,glob,json,datetime as dt,math
F,C=sys.argv[1:3]; BE=0.53; h="2021-12"
BASE=("USDJPY","EURJPY","GBPJPY","AUDUSD")
if os.path.exists(C): M=json.load(open(C))
else:
    M={}
    for b in BASE:
        m={}
        for f in glob.glob(f"{F}/{b}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(f,"rt")):
                    if r[0][14:16] in ("00","20"): m[r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
        M[b]=m
    json.dump(M,open(C,"w"))
def px(p,t):
    k=t.strftime("%m/%d/%Y %H:%M")
    if p=="AUDJPY":
        a,b=M["AUDUSD"].get(k),M["USDJPY"].get(k); return a*b if a and b else None
    return M[p].get(k)
def us_dst(d):
    def nth(y,m,n):
        x=dt.date(y,m,1); x+=dt.timedelta(days=(6-x.weekday())%7); return x+dt.timedelta(days=7*(n-1))
    return nth(d.year,3,2)<=d<nth(d.year,11,1)
# 回号(冬時間の JST 開始時刻[時,分], 長さ[時間], 夏に 1 時間早まるか)
R={"IG 2時間":[((hh,0),2,True) for hh in range(1,24,2)],"楽天":[(((9+2*i)%24,20),2,True) for i in range(10)],"GMO 3時間":[(((8+2*i)%24,0),3,False) for i in range(10)]}
PAIRS=("USDJPY","EURJPY","GBPJPY","AUDJPY")
def stat(v):
    if len(v)<100: return None
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]
    return 100*sum(w)/len(w),100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),(sum(w)/len(w)-BE)/math.sqrt(BE*(1-BE)/len(w)),len(w)
out=[]
for br,rounds in R.items():
    for (hh,mm),ln,dstf in rounds:
        for p in PAIRS:
            dn=[];al=[]
            d=dt.date(2016,12,1)
            while d<=dt.date(2026,11,27):
                # JST の開始時刻(冬)。0〜8 時台は「翌日」の早朝 = 前日の続き
                start=dt.datetime(d.year,d.month,d.day,hh,mm)-dt.timedelta(hours=9)   # UTC
                if dstf and us_dst((start).date()): start-=dt.timedelta(hours=1)
                wd=start.weekday()   # UTC の曜日
                if wd<5 and not (wd==0 and start.hour<1) and not (wd==4 and start.hour+ln>21):
                    a=px(p,start); b=px(p,start+dt.timedelta(hours=ln)); q=px(p,start-dt.timedelta(hours=4))
                    if a and b:
                        al.append((str(d),b>a))
                        if q and a<q: dn.append((str(d),b>a))
                d+=dt.timedelta(days=1)
            out.append((br,"%02d:%02d"%(hh,mm),ln,p,stat(dn),stat(al)))
print("回号の開始時に買い(HIGH)。直前 4 時間に下げた日だけ: 勝率(前半/後半) z n | 条件なし")
ok=0
for br,t,ln,p,s,a in out:
    if not s: continue
    flag=min(s[:3])>=56 and s[3]>=3.5; ok+=flag
    if flag or (min(s[:3])>=54.5 and s[3]>=2.5):
        print(br.ljust(8),"開始 %s(冬の JST)+%dh"%(t,ln),p,"%.1f (%.1f/%.1f) z%.1f n%d"%s,"|","%.1f"%a[0],"★" if flag else "△")
print("基準を満たす(★)数:",ok,"/",sum(1 for o in out if o[4]))
print("\n参考: USDJPY の全回号(条件つき)")
for br,t,ln,p,s,a in out:
    if p=="USDJPY" and s: print(br.ljust(8),t,"%.1f (%.1f/%.1f) z%.1f n%d"%s,"| 条件なし %.1f"%a[0])
