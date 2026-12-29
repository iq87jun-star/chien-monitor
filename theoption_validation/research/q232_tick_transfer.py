#!/usr/bin/env python3
"""Q232: Q225 と同じ脚・同じ日を、Deriv の側だけ 1 秒ごとの値(ティック)で数え直す。登録文 = ideas.csv の Q232。

建て値 = 処理の時刻 s(主は定刻 + 2 秒)より後の最初のティック、判定値 = s + 長さ 以前の最後のティック。条件は定刻 + 1 秒以前の最後のティック。
FXCM の側と、Deriv の 4 時間前の値は data/q225_{A,B,C,D}_rows.csv の列をそのまま使う。金額は使わない。ネットワークは使わない。
ティックの固定したファイル(data/q232_tick_files_sha256.txt)は公開しない(配信の丸ごとの写しになるため)。--ticks に置き場所を渡す。
--trades(デモの記録。非公開)を渡した時だけ校正 (t1)(t2) を行う。無い時は校正を飛ばし、答えには校正の決まりを当てない。
使い方: python3 -I -B q232_tick_transfer.py --ticks DIR --out DIR [--trades deriv_trades.csv]
"""
import argparse, csv, json, math, os, glob, statistics
from datetime import datetime, timezone, timedelta
from collections import defaultdict, OrderedDict
_ap=argparse.ArgumentParser(); _ap.add_argument('--ticks',required=True); _ap.add_argument('--out',required=True); _ap.add_argument('--trades')
ARG=_ap.parse_args(); os.makedirs(ARG.out,exist_ok=True)
OUT=os.path.join(ARG.out,''); TK=os.path.join(ARG.ticks,''); RD=os.path.join(os.path.dirname(os.path.abspath(__file__)),'')
UTC=timezone.utc
def mult(sym): return 1000 if sym.endswith('JPY') else 100000
def dig(sym): return 3 if sym.endswith('JPY') else 5
def I(x,sym): return int(round(float(x)*mult(sym)))
def F(i,sym): return '' if i is None else f'{i/mult(sym):.{dig(sym)}f}'
def pip(d,sym): return d/10.0
def ts(e): return '' if e is None else datetime.fromtimestamp(e,UTC).strftime('%Y-%m-%d %H:%M:%S')
def epoch(s): return int(datetime.strptime(s,'%Y-%m-%d %H:%M').replace(tzinfo=UTC).timestamp())

# ---------- ticks
W={}; chk=dict(windows=0,empty=0,unsorted=0,dup_sec=0,outside=0,bad_width=0,dup_window=0)
empties=[]
for fn in sorted(glob.glob(TK+'tw/*.jsonl')):
    for line in open(fn):
        o=json.loads(line); chk['windows']+=1
        k=(o['s'],o['a']+5)
        if k in W: chk['dup_window']+=1
        if o['b']-o['a']!=45: chk['bad_width']+=1
        t=o['times']; p=o['prices']; assert len(t)==len(p)
        if not t: chk['empty']+=1; empties.append((o['s'],ts(o['a']+5)))
        if any(b<a for a,b in zip(t,t[1:])): chk['unsorted']+=1
        if len(set(t))!=len(t): chk['dup_sec']+=1
        if any(x<o['a'] or x>o['b'] for x in t): chk['outside']+=1
        W[k]=[(a,I(b,o['s'])) for a,b in zip(t,p)]
def last_le(win,T):
    r=None
    for a,b in win or ():
        if a<=T: r=(a,b)
    return r
def first_gt(win,T):
    for a,b in win or ():
        if a>T: return (a,b)
    return None

# ---------- S&P signal (2)
g=json.load(open(RD+'calendars/gspc_daily.json'))['chart']['result'][0]
sp=[(datetime.fromtimestamp(a,UTC).strftime('%Y-%m-%d'),c) for a,c in zip(g['timestamp'],g['indicators']['quote'][0]['close']) if c is not None]
sp.sort()
def sig2(D):
    v=[x for x in sp if x[0]<D][-2:]
    old=(datetime.strptime(D,'%Y-%m-%d')-datetime.strptime(v[1][0],'%Y-%m-%d')).days
    return int(v[1][1]>v[0][1]) , old

LEN={'EJ02':240,'UJ02':240,'AJ02':240,'EJ04':120,'UJ04':120,'GJ04':120,'UJ05':60,'UJ0430':60,'UJ0445':60,'UJ0515':60,'UJ0545':60,'UJ0415':60,'ACM10':180}
ORDER={'A':['EJ02','EJ04','UJ05','UJ0430','UJ0445','UJ0515','UJ0545'],'B':['UJ02','AJ02','UJ04','GJ04','UJ0415'],
       'C':['ROLL4H','ROLL4H_GJ','ROLL4H_AJ','ROLL4H_UC','ROLL4H_GC'],'D':['USDJPY','EURJPY','GBPJPY','AUDJPY']}
EXTRA={'A':[],'B':['ACM10'],'C':['ROLL4H_EJ','ROLL4H_EU'],'D':[]}
def length(form,leg): return 60*(LEN[leg] if form in 'AB' else 240 if form=='C' else 16)
def up(form,leg): return form in 'AB' or leg=='ROLL4H_EU'
LINE={'A':3.0,'B':3.0,'C':5.0,'D':5.0}
DEL=[0,1,2,3,5,10,15,20,30]
rows=[]; sig2_old=0; sig2_mis=[]
for f in 'ABCD':
    for r in csv.DictReader(open(RD+f'data/q225_{f}_rows.csv',encoding='utf-8-sig')):
        sym=r['symbol']; leg=r['leg']; t=epoch(r['t_utc']); L=length(f,leg)
        x=dict(form=f,leg=leg,night=r['night'],symbol=sym,season=r['season'],t_utc=r['t_utc'],t=t,L=L,eligible=int(r['eligible']),
               excl=r['exclude_reason'],raw=r,
               fx_cond=int(r['fx_cond']) if r['fx_cond']!='' else None, fx_win=int(r['fx_win']) if r['fx_win']!='' else None,
               dv_cond=int(r['dv_cond']) if r['dv_cond']!='' else None, dv_win=int(r['dv_win']) if r['dv_win']!='' else None)
        need = not (f=='C' or leg=='ACM10')
        we=W.get((sym,t)); wx=W.get((sym,t+L))
        x['nowin']=[n for n,w in (('entry',we),('exit',wx)) if w is None]
        c=last_le(we,t+1) if need else None
        x['need']=need; x['c']=c; ref=I(r['dv_ref'],sym) if r['dv_ref']!='' else None; x['ref']=ref
        x['sig1']=x['sig2']=None
        if not need: x['tk_cond']=1
        elif f in 'AB': x['tk_cond']=None if c is None or ref is None else int(c[1]<ref)
        else:
            x['sig2'],old=sig2(r['night']); sig2_old+=old>5
            x['sig1']=None if c is None or ref is None else int(c[1]>ref)
            x['tk_cond']=None if x['sig1'] is None else int(x['sig1'] or x['sig2'])
            # consistency of signal 2 with table
            if r['fx_entry']!='':
                s1=float(r['fx_entry'])>float(r['fx_ref'])
                if int(s1 or x['sig2'])!=x['fx_cond']: sig2_mis.append((r['night'],leg))
        x['d']={}
        for d in DEL:
            s=t+d; e=first_gt(we,s); q=last_le(wx,s+L)
            m=[]
            if need and c is None: m.append('cond')
            if e is None: m.append('entry')
            if q is None: m.append('exit')
            w=None
            if e and q: w=int(q[1]>e[1]) if up(f,leg) else int(q[1]<e[1])
            x['d'][d]=dict(e=e,q=q,win=w,miss=m)
        rows.append(x)

# ---------- measures
def measure(rs,d,flip=None):
    """rs: eligible rows; uses delay d. flip=(id(row),newwin)"""
    rs=[x for x in rs if x['eligible']==1 and not x['d'][d]['miss']]
    n=defaultdict(lambda:[0]*6) # m,dn,nD,wD,nF,wF
    c=dict(eligible=len(rs),both=0,fx_only_fire=0,dv_only_fire=0,neither=0,both_win=0,fx_only_win=0,dv_only_win=0,both_lose=0,ties=0)
    bn=set()
    for x in rs:
        k=n[x['night']]; w=x['d'][d]['win']
        if flip and flip[0]==id(x): w=flip[1]
        fc,tc,fw=x['fx_cond'],x['tk_cond'],x['fx_win']
        if tc: k[2]+=1;k[3]+=w
        if fc: k[4]+=1;k[5]+=fw
        if fc and tc:
            c['both']+=1; k[0]+=1; k[1]+=w-fw; bn.add(x['night'])
            c['both_win']+=w and fw; c['fx_only_win']+=(fw and not w); c['dv_only_win']+=(w and not fw); c['both_lose']+=(not w and not fw)
            c['ties']+= x['d'][d]['e'][1]==x['d'][d]['q'][1]
        elif fc: c['fx_only_fire']+=1
        elif tc: c['dv_only_fire']+=1
        else: c['neither']+=1
    N=len(n); c['nights_N']=N; c['both_nights']=len(bn)
    c['fx_wins_both']=c['both_win']+c['fx_only_win']; c['tk_wins_both']=c['both_win']+c['dv_only_win']
    M=c['both']; ND=sum(k[2] for k in n.values());WD=sum(k[3] for k in n.values());NF=sum(k[4] for k in n.values());WF=sum(k[5] for k in n.values())
    c.update(ND=ND,WD=WD,NF=NF,WF=WF)
    for z in ('R','R_se','R_lo','R_hi','T','T_se','T_lo','T_hi'): c[z]=None
    if M:
        R=(c['dv_only_win']-c['fx_only_win'])/M; c['R']=100*R
        if N>1:
            se=math.sqrt(N/(N-1)*sum((k[1]-R*k[0])**2 for k in n.values()))/M
            c['R_se']=100*se;c['R_lo']=100*(R-1.645*se);c['R_hi']=100*(R+1.645*se)
    if ND and NF:
        T=WD/ND-WF/NF; c['T']=100*T
        if N>1:
            se=math.sqrt(N/(N-1)*sum(((k[3]-WD/ND*k[2])/ND-(k[5]-WF/NF*k[4])/NF)**2 for k in n.values()))
            c['T_se']=100*se;c['T_lo']=100*(T-1.645*se);c['T_hi']=100*(T+1.645*se)
    c['swap_share']=100*(c['fx_only_win']+c['dv_only_win'])/M if M else None
    a=M+c['fx_only_fire']+c['dv_only_fire']; c['cond_mismatch_share']=100*(a-M)/a if a else None
    return c
def judge(m,f):
    L=LINE[f]; V=[(m['R'],m['R_lo'],m['R_hi'])]+([] if f=='C' else [(m['T'],m['T_lo'],m['T_hi'])])
    if m['both']<100 or m['both_nights']<30: return 1
    if any(v<=-L and h<0 for v,l,h in V): return 2
    if any(v>=L and l>0 for v,l,h in V): return 3
    if all(-L/2<=v<L and l>-L for v,l,h in V): return 4
    return 5
TXT={1:'わからない(本数不足)',2:'写っていない(下に)',3:'写っていない(上に)',4:'写っている',5:'わからない'}
def verdict(f,d):
    rs=[x for x in rows if x['form']==f and x['leg'] in ORDER[f]]
    m=measure(rs,d); j=judge(m,f); txt=TXT[j]; mc=None
    if j in(2,3,4):
        want={4:(1,1,0),2:(1,0,1),3:(0,1,0)}[j]
        cand=[x for x in rs if x['eligible'] and not x['d'][d]['miss'] and x['fx_cond'] and x['tk_cond'] and (x['fx_win'],x['d'][d]['win'])==want[:2]]
        x=min(cand,key=lambda x:(x['t'],ORDER[f].index(x['leg'])))
        m2=measure(rs,d,(id(x),want[2])); j2=judge(m2,f)
        mc=dict(night=x['night'],leg=x['leg'],t_utc=x['t_utc'],R=m2['R'],R_lo=m2['R_lo'],R_hi=m2['R_hi'],T=m2['T'],T_lo=m2['T_lo'],T_hi=m2['T_hi'],result=TXT[j2])
        if j2!=j: txt={4:'わからない(ぎりぎり)',2:'写っていない(下に・ぎりぎり)',3:'写っていない(上に・ぎりぎり)'}[j]
    return m,txt,mc
res=OrderedDict(); res['tick_check']=chk; res['empty_windows']=empties
res['sig2_older_than_5d']=sig2_old; res['sig2_vs_table_mismatch']=sig2_mis
res['missing_window_objects']=[(x['form'],x['leg'],x['night'],x['nowin']) for x in rows if x['nowin']]
# ---------- calibration
data={}
for fn in glob.glob(TK+'data/*.json'):
    b=os.path.basename(fn)[:-5].split('_'); o=json.load(open(fn))['history']
    data[(b[0],int(b[1])+15)]=[(int(a),I(p,b[0])) for a,p in zip(o['times'],o['prices'])]
dd=[]
for k,v in data.items():
    if k in W:
        a=dict(v); 
        if {z:q for z,q in v if k[1]-5<=z<=k[1]+40}!=dict(W[k]): dd.append((k[0],ts(k[1])))
res['tw_vs_data']=dict(shared=sum(k in W for k in data),different=dd)
FIRST=['UJ02','UJ04','UJ0415','UJ0430','UJ0445','UJ05','UJ0515','UJ0545','ACM10']
JST={'UJ02':'17:00','UJ04':'19:00','UJ0415':'19:15','UJ0430':'19:30','UJ0445':'19:45','UJ05':'20:00','UJ0515':'20:15','UJ0545':'20:45'}
t1=[];t2=[]
for r in (csv.DictReader(open(ARG.trades,encoding='utf-8-sig')) if ARG.trades else ()):
    leg=r['leg']
    if leg not in FIRST or r['date']>'2026-12-28': continue
    t=epoch(r['date']+' 01:00') if leg=='ACM10' else epoch((datetime.strptime(r['date'],'%Y-%m-%d')-timedelta(days=1)).strftime('%Y-%m-%d ')+JST[leg])
    sym=r['symbol']; L=60*int(r['duration_min']); assert L==60*LEN[leg]
    we=data.get((sym,t)) or W.get((sym,t)); wx=data.get((sym,t+L)) or W.get((sym,t+L))
    c=last_le(we,t+1)
    if we: t1.append(dict(date=r['date'],leg=leg,status=r['status'],quote=r['spot'],tick=F(c[1],sym) if c else '',tick_time=ts(c[0]) if c else '',same=bool(c and c[1]==I(r['spot'],sym))))
    else: t1.append(dict(date=r['date'],leg=leg,status=r['status'],quote=r['spot'],tick='',tick_time='',same=None))
    if r['status'] in('won','lost'):
        o={}
        for d in (1,2):
            e=first_gt(we,t+d); q=last_le(wx,t+d+L); o[d]=(e,q,(int(q[1]>e[1]) if e and q else None))
        e,q,w=o[2]; act=int(r['status']=='won'); 
        df=None if w is None else pip(q[1]-e[1],sym)
        t2.append(dict(date=r['date'],leg=leg,buy=r['t_buy_utc'],entry=F(e[1],sym) if e else '',entry_time=ts(e[0]) if e else '',exit=F(q[1],sym) if q else '',exit_time=ts(q[0]) if q else '',
            diff_pip=df,sub=w,actual=act,same=None if w is None else w==act,clear=bool(w is not None and w!=act and abs(df)>=2.0),sub_s1=o[1][2]))
cal=dict(t1=t1,t1_n=sum(z['same'] is not None for z in t1),t1_miss=sum(z['same'] is False for z in t1),t2=t2,t2_n=sum(z['same'] is not None for z in t2),
  t2_diff=sum(z['same'] is False for z in t2),t2_clear=sum(z['clear'] for z in t2))
cal['bad']=cal['t1_miss']>=2 or cal['t2_clear']>=2; cal['done']=bool(ARG.trades)
res['calibration']=cal
# ---------- verdicts
res['verdicts']=OrderedDict()
for f in 'ABCD':
    o={}
    for d in (2,1):
        m,v,mc=verdict(f,d); o[f's{d}']=dict(measure=m,answer=v,margin=mc)
    a,b=o['s2']['answer'],o['s1']['answer']
    fin=a if a==b else 'わからない(秒しだい)'
    if fin=='写っている' and cal['bad']: fin='わからない(校正が悪い)'
    if fin=='写っている' and f in 'CD': fin='写っている(実物の契約での照合なし)'
    o['final']=fin; res['verdicts'][f]=o
# ---------- (1)
GR=OrderedDict((f,(f,ORDER[f])) for f in 'ABCD'); GR['ACM10']=('B',['ACM10']); GR['ROLL4H_EJ']=('C',['ROLL4H_EJ']); GR['ROLL4H_EU']=('C',['ROLL4H_EU'])
def sel(f,legs,season=None): return [x for x in rows if x['form']==f and x['leg'] in legs and (season is None or x['season']==season)]
res['delay']=OrderedDict((g,{d:measure(sel(*v),d) for d in DEL}) for g,v in GR.items())
res['fast_needed']={f:[d for d in DEL if d<=10 and res['delay'][f][d]['R']<-LINE[f]/2] for f in 'ABCD'}
# ---------- (2)
df=[]
for x in rows:
    if x['raw']['deriv_bars']!='1': continue
    m=x['d'][2]
    cd = x['need'] and x['tk_cond'] is not None and x['dv_cond'] is not None and x['tk_cond']!=x['dv_cond']
    wd = m['win'] is not None and x['dv_win'] is not None and m['win']!=x['dv_win']
    x['v1c'],x['v1w']=cd,wd
    if cd or wd:
        s=x['symbol'];r=x['raw']
        df.append(dict(form=x['form'],leg=x['leg'],night=x['night'],season=x['season'],target=int(x['eligible']==1 and not m['miss']),cond_diff=int(cd),win_diff=int(wd),dv_ref=r['dv_ref'],dv_entry=r['dv_entry'],dv_exit=r['dv_exit'],dv_cond=x['dv_cond'],dv_win=x['dv_win'],
          cond_tick=F(x['c'][1],s) if x['c'] else '',entry=F(m['e'][1],s) if m['e'] else '',exit=F(m['q'][1],s) if m['q'] else '',tk_cond=x['tk_cond'],tk_win=m['win'],both=int(bool(x['fx_cond'] and x['tk_cond'])),fx_cond=x['fx_cond'],fx_win=x['fx_win']))
def cnt(f,legs):
    o={}
    for nm,q in (('target',lambda x:x['eligible']==1 and not x['d'][2]['miss']),('all',lambda x:x['raw']['deriv_bars']=='1' and not x['d'][2]['miss'])):
        z=[x for x in sel(f,legs) if q(x)]
        o[nm]=dict(n=len(z),cond_diff=sum(x['v1c'] for x in z),win_diff=sum(x['v1w'] for x in z),win_diff_when_fired_both=sum(x['v1w'] for x in z if x['tk_cond'] and x['dv_cond']),
           n_fired_both=sum(1 for x in z if x['tk_cond'] and x['dv_cond']),new_loss=sum(x['v1w'] and x['d'][2]['win']==0 for x in z),new_win=sum(x['v1w'] and x['d'][2]['win']==1 for x in z))
    return o
res['vs_one_minute']=dict(counts=OrderedDict((g,cnt(*v)) for g,v in GR.items()),list=df)
# ---------- (3)
def st(v):
    if not v: return dict(n=0)
    v=sorted(v); return dict(n=len(v),median=statistics.median(v),p95=v[math.ceil(0.95*len(v)-1e-9)-1],max=v[-1],over2=sum(a>2 for a in v),over5=sum(a>5 for a in v))
def gaps(z):
    return dict(entry=st([x['d'][2]['e'][0]-(x['t']+2) for x in z]),exit=st([x['t']+2+x['L']-x['d'][2]['q'][0] for x in z]))
gp=[]
def addg(g,f,legs):
    for sc,q in (('対象',lambda x:x['eligible']==1),('全部',lambda x:True)):
        for se in ('winter','summer',None):
            z=[x for x in sel(f,legs,se) if q(x) and not x['d'][2]['miss']]
            if z: gp.append(dict(group=g,scope=sc,season=se or 'all',**gaps(z)))
for g,v in GR.items(): addg(g,*v)
for f in 'AB':
    for l in ORDER[f]: addg(f+':'+l,f,[l])
res['gaps']=gp
# ---------- (4)
un=[]
for f in 'ABCD':
    for l in ORDER[f]+EXTRA[f]:
        for se in ('winter','summer'):
            z=[x for x in sel(f,[l],se) if x['eligible']==0 and x['excl'] in('幅の門','FXCM の足なし')]
            fired=[x for x in z if x['tk_cond']==1]
            ok=[x for x in fired if x['d'][2]['win'] is not None and not x['d'][2]['miss']]
            un.append(dict(form=f,leg=l,season=se,leg_nights=len(z),cond_unknown=sum(x['tk_cond'] is None for x in z),fired=len(fired),fired_width=sum(x['excl']=='幅の門' for x in fired),fired_nofx=sum(x['excl']!='幅の門' for x in fired),
                 decided=len(ok),wins=sum(x['d'][2]['win'] for x in ok),no_tick=[(x['night'],x['d'][2]['miss']) for x in fired if x['d'][2]['miss']]))
res['uncounted']=un
# ---------- (5)
br=[]
def addb(g,f,legs):
    for se in ('winter','summer',None):
        z=sel(f,legs,se); m=measure(z,2)
        if m['eligible']: br.append(dict(group=g,season=se or 'all',**m))
for f in 'ABCD':
    addb(f,f,ORDER[f])
    for l in ORDER[f]+EXTRA[f]: addb(f+':'+l,f,[l])
for f in 'AB':
    syms=OrderedDict((x['symbol'],1) for x in sel(f,ORDER[f]))
    for s in syms:
        for se in ('winter','summer',None):
            m=measure([x for x in sel(f,ORDER[f],se) if x['symbol']==s],2)
            if m['eligible']: br.append(dict(group=f+':'+s,season=se or 'all',**m))
res['breakdown']=br
res['worry_legs']=[b['group'] for b in br if b['group'].startswith('A:') and 'frx' not in b['group'] and b['season']=='all' and b['fx_only_win']-b['dv_only_win']>=4]
# ---------- (6), missing
sw=[];cm=[];mi=[]
for x in rows:
    m=x['d'][2]; r=x['raw']; s=x['symbol']
    b=dict(form=x['form'],leg=x['leg'],night=x['night'],season=x['season'],fx_ref=r['fx_ref'],fx_entry=r['fx_entry'],fx_exit=r['fx_exit'],dv_ref=r['dv_ref'],cond_tick=F(x['c'][1],s) if x['c'] else '',entry=F(m['e'][1],s) if m['e'] else '',exit=F(m['q'][1],s) if m['q'] else '',fx_cond=x['fx_cond'],tk_cond=x['tk_cond'],fx_win=x['fx_win'],tk_win=m['win'],dv_cond=x['dv_cond'],dv_win=x['dv_win'])
    if x['eligible'] and not m['miss']:
        if x['fx_cond'] and x['tk_cond'] and x['fx_win']!=m['win']: sw.append(b)
        if x['fx_cond']!=x['tk_cond']: cm.append(b)
    md=[d for d in DEL if x['d'][d]['miss']]
    if md: mi.append(dict(form=x['form'],leg=x['leg'],night=x['night'],season=x['season'],eligible=x['eligible'],excl=x['excl'],miss_s2=m['miss'],by_delay={d:x['d'][d]['miss'] for d in md}))
res['swapped']=sw;res['cond_mismatch']=cm;res['missing']=mi
json.dump(res,open(OUT+'result.json','w'),ensure_ascii=False,indent=1)
# ---------- rows.csv
H='form,leg,night,symbol,season,t_utc,eligible,exclude_reason,fx_cond,fx_win,dv_ref,cond_tick_time,cond_tick,entry_time,entry,exit_time,exit,tk_cond,tk_win,missing,entry_s1,exit_s1,tk_win_s1,missing_s1'.split(',')
B=lambda v:'' if v is None else v
with open(OUT+'rows.csv','w',newline='') as fh:
    w=csv.writer(fh); w.writerow(H)
    for x in rows:
        s=x['symbol'];m=x['d'][2];n=x['d'][1];g=lambda p,i:'' if p is None else (ts(p[0]) if i==0 else F(p[1],s))
        w.writerow([x['form'],x['leg'],x['night'],s,x['season'],x['t_utc'],x['eligible'],x['excl'],B(x['fx_cond']),B(x['fx_win']),x['raw']['dv_ref'],g(x['c'],0),g(x['c'],1),g(m['e'],0),g(m['e'],1),g(m['q'],0),g(m['q'],1),B(x['tk_cond']),B(m['win']),'+'.join(m['miss']),g(n['e'],1),g(n['q'],1),B(n['win']),'+'.join(n['miss'])])
print({k:res[k] for k in('tick_check','sig2_older_than_5d','sig2_vs_table_mismatch','missing_window_objects','tw_vs_data','fast_needed','worry_legs')})
print('cal',{k:cal[k] for k in cal if k not in('t1','t2')}); print([z for z in t1 if z['same'] is not True]); 
for z in t2: print(z)
print(json.dumps(res['verdicts'],ensure_ascii=False,indent=1))
