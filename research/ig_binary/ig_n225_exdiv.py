import json, sys, datetime as dt, statistics, math
j = json.load(open(sys.argv[1]))["chart"]["result"][0]; q = j["indicators"]["quote"][0]
rows = [(dt.datetime.utcfromtimestamp(t).date() if dt.datetime.utcfromtimestamp(t).hour < 15 else dt.datetime.utcfromtimestamp(t).date() + dt.timedelta(days=1), o, c) for t, o, c in zip(j["timestamp"], q["open"], q["close"]) if o and c]
days = [r[0] for r in rows]; ix = {d: i for i, d in enumerate(days)}
print("データ", days[0], "〜", days[-1], len(days), "日")
def exdate(y, m):
    last = max(d for d in days if d.year == y and d.month == m); i = ix[last]
    k = 2 if (y, m) >= (2019, 7) else 3          # 権利付き最終日 = 月末の最終営業日の 2(2019-07 より前は 3)営業日前、落ち日はその翌営業日
    return days[i - k + 1]
out = []; ctl = []
for y in range(2006, 2027):
    for m in (3, 9):
        if (y, m) > (days[-1].year, days[-1].month): continue
        try: d = exdate(y, m)
        except ValueError: continue
        i = ix[d]; pc, o, c = rows[i - 1][2], rows[i][1], rows[i][2]
        out.append((d, m, 100 * (o / pc - 1), 100 * (c / o - 1), 100 * (c / pc - 1)))
for i in range(1, len(rows)): ctl.append(100 * (rows[i][2] / rows[i][1] - 1))
for m, lab in ((3, "3 月"), (9, "9 月"), (0, "合計")):
    v = [x for x in out if m == 0 or x[1] == m]; oc = [x[3] for x in v]
    print("%s の配当落ち日 n%d: 前日終値→始値 平均 %+.2f%% / 始値→終値 平均 %+.2f%%(t%.1f)・上げた日 %d/%d / 前日終値→終値 %+.2f%%"
          % (lab, len(v), sum(x[2] for x in v) / len(v), sum(oc) / len(oc), (sum(oc) / len(oc)) / (statistics.pstdev(oc) / math.sqrt(len(oc))), sum(x > 0 for x in oc), len(oc), sum(x[4] for x in v) / len(v)))
print("対照(全部の日): 始値→終値 平均 %+.3f%%・上げた日 %.1f%%" % (sum(ctl) / len(ctl), 100 * sum(x > 0 for x in ctl) / len(ctl)))
for x in out[-12:]: print("  %s 始値まで %+.2f%% 始値→終値 %+.2f%%" % (x[0], x[2], x[3]))
