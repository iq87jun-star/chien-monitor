# -*- coding: utf-8 -*-
"""財務省「対外及び対内証券売買契約等の状況(週次・指定報告機関ベース)」の CSV を取得して、週ごとの表に直す(docs/244 Q324)。
保存先 data_mof/(git 管理外)。使い方: cd research && python3 fetch_mof_weekly.py   読み込み: from fetch_mof_weekly import load_mof"""
import os, re, io, subprocess
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "data_mof"); RAW = os.path.join(OUT, "week.csv")
URL = "https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv"
def fetch():
    os.makedirs(OUT, exist_ok=True); raw = subprocess.run(["curl", "-s", "--max-time", "60", URL], capture_output=True).stdout
    assert len(raw) > 100000, len(raw); open(RAW, "wb").write(raw); return len(raw)
def _num(s):
    s = str(s).strip().replace(",", "")
    try: return float(s)
    except ValueError: return float("nan")
def load_mof():
    """週の終わり(土曜)を index に、out_sub(対外 小計ネット)・in_sub(対内 小計ネット)・x = out_sub − in_sub(億円)。"""
    txt = open(RAW, "rb").read().decode("cp932", errors="replace"); rows = []
    for rec in pd.read_csv(io.StringIO(txt), header=None, dtype=str, keep_default_na=False).itertuples(index=False):
        p = str(rec[0]).replace("．", ".").replace(" ", "").replace("　", "")
        m = re.match(r"^(\d{4})\.(\d{1,2})\.(\d{1,2})～(?:(\d{4})\.)?(\d{1,2})\.(\d{1,2})$", p)   # 年をまたぐ週は終わりに年が付く
        if not m: continue
        y, m1, d1 = int(m.group(1)), int(m.group(2)), int(m.group(3)); m2, d2 = int(m.group(5)), int(m.group(6)); y2 = int(m.group(4)) if m.group(4) else y + (1 if m2 < m1 else 0)
        s = pd.Timestamp(y, m1, d1); e = pd.Timestamp(y2, m2, d2)
        assert (e - s).days == 6 and e.day_of_week == 5, (p, s, e)
        rows.append(dict(start=s, end=e, out_sub=_num(rec[7]), in_sub=_num(rec[18])))
    D = pd.DataFrame(rows).drop_duplicates("end").set_index("end").sort_index(); D["x"] = D.out_sub - D.in_sub; return D
if __name__ == "__main__":
    print("bytes", fetch()); D = load_mof(); print(len(D), D.index.min().date(), D.index.max().date(), int(D.x.isna().sum()))
