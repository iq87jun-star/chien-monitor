#!/usr/bin/env python3
"""Q262 の 2 段目: 型を 1 つ(甲か乙 × 長さ × 数える年)作り、答え(上がる見込み)を書く。登録文面(ideas.csv の Q262)どおりの設定で、作り直しはしない。勝ち負けはここでは数えない。
学ぶ行 = 数える年の前の 6 年(乙は 3 年)の、買うかを決める時刻の全部(知っている時刻も入れる)。同値(どちらを買っても勝ちにならない = 動きが 0.1 pip 未満。乙は 0.01 未満)の行は外す。通貨はまとめて 1 つの型。
答えを書く行 = その年の全部と、その前の 60 日(1 年目の「直前 60 日の答え」に使う)。
使い方: python -I -B q262_fit.py <fx|cr> <q262_table.py の出力フォルダー> <答えの出力フォルダー> <年> <長さ>"""
import sys, os, gzip, time, datetime as dt
sys.dont_write_bytecode = True
import numpy as np, lightgbm as lgb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from q250_burst import FX, CR, Z0
PRM = dict(objective='binary', num_leaves=63, min_data_in_leaf=2000, learning_rate=.05, feature_fraction=.6, bagging_fraction=.5, bagging_freq=1, seed=262, num_threads=2, deterministic=True, force_col_wise=True, verbosity=-1); TREES = 300; BACK = {'fx': 6, 'cr': 3}
di = lambda y: (dt.date(y, 1, 1) - Z0).days
def main(kind, tab, out, year, L):
    t0 = time.time(); year = int(year); P = FX if kind == 'fx' else CR; a, b, c = di(year - BACK[kind]), di(year), di(year + 1); names = open(os.path.join(tab, 'names_%s.txt' % kind), encoding='utf-8').read().split(); K = []; tie = 0
    for p in P:
        m = np.load(os.path.join(tab, p + '_m.npz')); d, e, x, u = m['day'], m['e'].astype(np.int64), m['x' + L].astype(np.int64), int(m['u']); g = (d >= a) & (d < b) & (x >= 0); r = x - e; k = np.flatnonzero(g & (np.abs(r) >= u)); tie += int(g.sum()) - len(k); K.append((p, k, r[k] > 0, np.searchsorted(d, b - 60), np.searchsorted(d, c)))
    n = sum(len(k) for _, k, *_ in K); X = np.empty((n, len(names)), np.float32); y = np.concatenate([z for _, _, z, *_ in K]).astype(np.float32); i = 0
    for p, k, *_ in K:
        M = np.load(os.path.join(tab, p + '_X.npy'), mmap_mode='r')
        for j in range(0, len(k), 200000): q = k[j:j + 200000]; X[i:i + len(q)] = M[q[0]:q[-1] + 1][q - q[0]]; i += len(q)
    assert i == n; ds = lgb.Dataset(X, label=y, categorical_feature=[names.index('銘柄')], params=PRM, free_raw_data=True).construct(); del X; t1 = time.time(); B = lgb.train(PRM, ds, num_boost_round=TREES); t2 = time.time(); R = {}
    for p, _, _, i0, i1 in K: M = np.load(os.path.join(tab, p + '_X.npy'), mmap_mode='r'); R['i_' + p] = np.array((i0, i1)); R['p_' + p] = B.predict(np.asarray(M[i0:i1]), num_threads=2).astype(np.float32) if i1 > i0 else np.zeros(0, np.float32)
    os.makedirs(out, exist_ok=True); f = os.path.join(out, '%s_%d_%s' % (kind, year, L)); np.savez(f + '.npz', gain=B.feature_importance('gain'), split=B.feature_importance('split'), n=n, tie=tie, up=float(y.mean()), **R); gzip.open(f + '.model.txt.gz', 'wt', encoding='utf-8').write(B.model_to_string())
    print('%s %d 年 %s 分: 学んだ行 %d(外した同値 %d、上がった割合 %.4f)、木 %d、答え %d 行。表 %.0f 秒・学ぶ %.0f 秒・答え %.0f 秒' % (kind, year, L, n, tie, y.mean(), B.num_trees(), sum(len(R['p_' + p]) for p in P), t1 - t0, t2 - t1, time.time() - t2), flush=True)
if __name__ == '__main__': main(*sys.argv[1:6])
