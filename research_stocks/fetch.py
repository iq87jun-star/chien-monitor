import pandas as pd, yfinance as yf, sys
def get(tickers, out):
    df = yf.download(tickers, start='2008-01-01', end='2026-12-09', auto_adjust=True, group_by='column', threads=True, progress=False)
    df.to_pickle(out); print(out, df.shape)
us = pd.read_csv('data/sp500_members.csv').Symbol.str.replace('.','-',regex=False).tolist() + ['SPY']
jp = [c+'.T' for c in open('data/jp_large_codes.txt').read().split()] + ['1306.T']
get(us,'data/us.pkl'); get(jp,'data/jp.pkl')
