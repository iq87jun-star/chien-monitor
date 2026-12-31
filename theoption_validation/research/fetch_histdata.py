#!/usr/bin/env python3
"""HistData.com の無料の公開データ(1 分足・Bid)を、サイトの通常のダウンロードの形(ページの入力欄をそのまま送る)で取る。1 回に 1 ファイル、間を空ける。
終わった年は年ごと、今年は月ごとのファイル。指数の記号は SPXUSD・NSXUSD・JPXJPY・GRXEUR・ETXEUR(2019-01 まで)・FRXEUR・UKXGBP・HKXHKD・AUXAUD。
使い方: python3 -I -B fetch_histdata.py <置き場> <記号> <年> [月]
"""
import sys, re, time, os, urllib.request, urllib.parse, http.cookiejar
def fetch(out, pair, year, month=None):
    name = "%s_%s%s.zip" % (pair, year, "%02d" % month if month else ""); p = os.path.join(out, name)
    if os.path.exists(p) and os.path.getsize(p) > 1000: return "have " + name
    page = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/%s/%s%s" % (pair.lower(), year, "/%d" % month if month else "")
    cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    html = op.open(page, timeout=60).read().decode("utf-8", "replace")
    m = re.search(r'<form id="file_down".*?</form>', html, flags=re.S)
    if not m: return "no form " + name
    fields = dict(re.findall(r'name="(\w+)" id="\w+" value="([^"]*)"', m.group(0)))
    time.sleep(2)
    req = urllib.request.Request("https://www.histdata.com/get.php", data=urllib.parse.urlencode(fields).encode(), headers={"Referer": page})
    body = op.open(req, timeout=180).read()
    if body[:2] != b"PK": return "not a zip (%d bytes): %r" % (len(body), body[:80])
    open(p, "wb").write(body); return "ok %s %d bytes" % (name, len(body))
if __name__ == "__main__":
    a = sys.argv; print(fetch(a[1], a[2], int(a[3]), int(a[4]) if len(a) > 4 else None), flush=True)
