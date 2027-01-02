# 1.65 の to_live.py に、to_live_166.patch の to_live.py の分だけを当てて、1.66 の to_live.py を作る(確かめ用)。
# 使い方: python apply166.py <1.65 の to_live.py> <to_live_166.patch> <書き出す先>
# 1 行でも合わなければ、何も書かずに止まる。できた物の指紋(sha256)が、点検した 1.66 と同じ時だけ書き出す。
import hashlib, re, sys
WANT = "b9d55f6730e38c993892402a083c499dc53eb07ab4f47ef389a88bf8176c54e1"
src, patch, dst = sys.argv[1:4]
old = open(src, "rb").read().decode("utf-8").split("\n")
out, pos, on = [], 0, False
for ln in open(patch, "rb").read().decode("utf-8").split("\n"):
    if ln.startswith("--- "): on = False; continue
    if ln.startswith("+++ "): on = ln.split("\t")[0].strip().endswith("/to_live.py") and "test_" not in ln; continue
    if not on: continue
    m = re.match(r"@@ -(\d+)", ln)
    if m: n = int(m.group(1)) - 1; out += old[pos:n]; pos = n; continue
    if ln[:1] in (" ", "-"):
        if pos >= len(old) or old[pos] != ln[1:]: sys.exit(f"合わない行があります(元の {pos + 1} 行目)。何も書いていません")
        if ln[0] == " ": out.append(old[pos])
        pos += 1
    elif ln[:1] == "+": out.append(ln[1:])
new = "\n".join(out + old[pos:]).encode("utf-8")
if hashlib.sha256(new).hexdigest() != WANT: sys.exit("できた物が、点検した 1.66 と違います。何も書いていません")
open(dst, "wb").write(new); print("1.66 の to_live.py を作りました(点検した物と同じ)")
