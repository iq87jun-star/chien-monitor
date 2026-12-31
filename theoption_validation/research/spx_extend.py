"""S&P500 の日足(calendars/gspc_daily.json と同じ形)を、セントルイス連銀の公開の表(SP500。直近 10 年の終値)で新しい日まで伸ばした写しを作る。元のファイルは変えない(ほかの道具が sha256 で確かめているため)。
重なる日のうち新しいほうの 250 日で、終値が 0.05 より違う日・片方にしか無い日があれば、名指しして止まる(もっと古い違いは、出すだけ。2019-08-12・2020-05-11・2021-08-11 の 3 日で、上げ下げの向きは同じ)。ネットにはつながない。
使い方: curl -s -o sp500.csv "https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500" → python3 -I -B spx_extend.py <gspc_daily.json> <sp500.csv> <出力 json>"""
import csv, datetime as dt, json, sys
UTC = dt.timezone.utc
def main(src, new, out):
    j = json.load(open(src)); r = j["chart"]["result"][0]; q = r["indicators"]["quote"][0]; day = lambda t: dt.datetime.fromtimestamp(t, UTC).date()
    old = {day(t): c for t, c in zip(r["timestamp"], q["close"]) if c}; end = max(old)
    add = {dt.date.fromisoformat(a): float(b) for a, b in list(csv.reader(open(new)))[1:] if b not in ("", ".")}; lo = min(add)
    far = sorted(set(old) & set(add))[-250]; bad = [(d, f"{d}: {old[d]:.2f} / {add[d]:.2f}") for d in sorted(old) if d in add and abs(old[d] - add[d]) > .05]; one = [d for d in sorted(set(old) ^ set(add)) if lo <= d <= end]
    if bad or one: print(f"違い(元 / 新しい表): {[x for _, x in bad]}・片方だけの日 {[str(d) for d in one]}")
    if any(d >= far for d, _ in bad) or any(d >= far for d in one): sys.exit(f"{far} より後で合わない。出どころを確かめてから")
    z = [d for d in sorted(add) if d > end]; r["timestamp"] += [int(dt.datetime(d.year, d.month, d.day, 14, 30, tzinfo=UTC).timestamp()) for d in z]; q["close"] += [add[d] for d in z]
    json.dump(dict(chart=dict(result=[dict(meta=r["meta"], timestamp=r["timestamp"], indicators=dict(quote=[dict(close=q["close"])]))])), open(out, "w")); print(f"重なる日 {sum(d in add for d in old)} を比べた。{end} までを、{max(add)} まで伸ばした({len(z)} 日)")
if __name__ == "__main__": main(*sys.argv[1:]) if len(sys.argv) == 4 else sys.exit(__doc__)
