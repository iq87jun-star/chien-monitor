#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""theoption の記録フォルダ(to_config.json の out)を、記録専用の非公開 GitHub リポジトリと合わせる(追補288、ユーザー決定 2026-12-13「今日から GitHub で進めて」)。取引はしない。

クラウドのサーバーでは Google にログインできず、rclone の共用の窓口も制限に掛かったため、Google ドライブの代わりに GitHub を「2 台と Claude が共に読める場所」にする。
  - 本番の機械: 自分の記録(フォルダ直下)を送り、予備の記録(standby/)を受け取る。
  - 予備の機械: 本番の記録を受け取り(生きている印・発注の記録・落ち込みの決まりの状態)、自分の記録(standby/)を送る。
  - 両方が変えたファイルは、その経路の持ち主(直下 = 本番、standby/ = 予備)を優先する。生きている印だけは、時刻の新しいほうを残す(二重の発注の防止が両方に見えるように)。
  - 消すことはしない。probe の大きな記録・MT5 の記録・5MB 超・10 日より古い jsonl は送らない。
設定: ユーザー環境変数 CHIEN_RECORDS_REPO(例 owner/chien-records)と CHIEN_RECORDS_TOKEN(そのリポジトリだけ・Contents の読み書きだけの鍵)。無ければ何もしない。
金額の入った記録を置くのはこの専用リポジトリだけ。検証と発注プログラムのリポジトリには、これまでどおり金額を書かない。
"""
import os, sys, json, base64, hashlib, time, urllib.request, urllib.parse, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
API = "https://api.github.com"; BRANCH = "main"
MAX_BYTES = 5_000_000; RECENT_DAYS = 10; MAX_UP = 40; MAX_DOWN = 80; DEADLINE_S = 75; LOCK_S = 150
EXTS = (".csv", ".jsonl", ".json", ".txt"); SKIP_PREFIX = ("probe_", "ChienMT_", "~", "."); HB = "_diag/heartbeat_primary.json"

def load_cfg():
    try: c = json.load(open(os.path.join(HERE, "to_config.json"), encoding="utf-8-sig"))
    except Exception: c = {}
    return c if isinstance(c, dict) else {}

def role_of(cfg):
    r = str(cfg.get("role", "primary")).strip().lower(); return r if r in ("primary", "standby") else "primary"

def blob_sha(data): return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()

def name_ok(rel):
    parts = rel.split("/")
    return rel.lower().endswith(EXTS) and not any(p.startswith(SKIP_PREFIX) for p in parts) and "__pycache__" not in parts

def local_ok(rel, size, mtime, now):
    if not name_ok(rel) or size > MAX_BYTES: return False
    return not (rel.lower().endswith(".jsonl") and now - mtime > RECENT_DAYS * 86400)

def api(method, path, token, body=None, timeout=20):
    """GitHub の REST。戻り値は (status, 本文の dict か None)。通信の失敗は (None, None)。"""
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(API + path, data=data, method=method, headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "chien-records-sync", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode("utf-8") or "null")
        except Exception: return e.code, None
    except Exception: return None, None

def remote_tree(repo, token, api=api):
    """{経路: (sha, 大きさ)}。空のリポジトリは {}。読めなければ None。"""
    st, j = api("GET", f"/repos/{repo}/git/trees/{BRANCH}?recursive=1", token)
    if st in (404, 409): return {}
    if st != 200 or not isinstance(j, dict): return None
    return {t["path"]: (t["sha"], t.get("size", 0)) for t in j.get("tree", []) if t.get("type") == "blob"}

def hb_time(data):
    try: return str(json.loads(data.decode("utf-8-sig")).get("t", ""))
    except Exception: return ""
def hb_claim(data):   # v1.55: 本番の宣言の時刻(新しい宣言の印を優先して両方の機械に届ける)
    try: return str(json.loads(data.decode("utf-8-sig")).get("claim_t", "") or "")
    except Exception: return ""

def decide(rel, L, R, S, role, lt="", rt="", lc="", rc=""):
    """L = 手元の sha、R = リポジトリの sha、S = 前回合わせた時の sha。戻り値は "up" / "down" / None。"""
    mine = rel.startswith("standby/") if role == "standby" else not rel.startswith("standby/")
    if L == R: return None
    if L is None: return "down"
    if R is None: return "up" if mine else None
    if rel == HB:
        if rc != lc: return "down" if rc > lc else ("up" if mine else None)   # v1.55: 新しい本番の宣言が勝つ
        return "down" if rt > lt else ("up" if mine and lt > rt else None)
    if L == S: return "down"
    return "up" if mine else "down"

def sync(out_dir, repo, token, role, state_path, now=None, api=api, deadline_s=DEADLINE_S):
    now = time.time() if now is None else now; t0 = time.time(); res = {"up": 0, "down": 0, "fail": 0, "skip": 0}
    tree = remote_tree(repo, token, api)
    if tree is None: res["error"] = "tree"; return res
    try: state = json.load(open(state_path, encoding="utf-8"))
    except Exception: state = {}
    local = {}
    for root, dirs, files in os.walk(out_dir):
        dirs[:] = [d for d in dirs if not d.startswith(SKIP_PREFIX) and d != "__pycache__"]
        for fn in files:
            p = os.path.join(root, fn); rel = os.path.relpath(p, out_dir).replace(os.sep, "/")
            try: st = os.stat(p)
            except OSError: continue
            if local_ok(rel, st.st_size, st.st_mtime, now): local[rel] = p
    paths = sorted(set(local) | {r for r, (_, size) in tree.items() if name_ok(r) and size <= MAX_BYTES}, key=lambda r: (r != HB, r))
    def get_blob(sha):
        st, j = api("GET", f"/repos/{repo}/git/blobs/{sha}", token)
        return base64.b64decode(j["content"]) if st == 200 and isinstance(j, dict) and "content" in j else None
    for rel in paths:
        if time.time() - t0 > deadline_s: res["skip"] += 1; continue
        data = None; L = None
        if rel in local:
            try: data = open(local[rel], "rb").read(); L = blob_sha(data)
            except OSError: continue
        R = tree.get(rel, (None, 0))[0]; lt = rt = lc = rc = ""; rdata = None
        if rel == HB and L and R and L != R:
            rdata = get_blob(R); lt = hb_time(data); rt = hb_time(rdata or b""); lc = hb_claim(data); rc = hb_claim(rdata or b"")
        act = decide(rel, L, R, state.get(rel), role, lt, rt, lc, rc)
        if act is None:
            if L is not None and L == R: state[rel] = L
            continue
        if act == "down":
            if res["down"] >= MAX_DOWN: res["skip"] += 1; continue
            rdata = rdata if rdata is not None else get_blob(R)
            if rdata is None: res["fail"] += 1; continue
            dst = os.path.join(out_dir, *rel.split("/")); os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                with open(dst + ".synctmp", "wb") as f: f.write(rdata)
                os.replace(dst + ".synctmp", dst); state[rel] = R; res["down"] += 1
            except OSError: res["fail"] += 1
        else:
            if res["up"] >= MAX_UP: res["skip"] += 1; continue
            body = {"message": f"{role}: {rel}", "content": base64.b64encode(data).decode("ascii"), "branch": BRANCH}
            if R: body["sha"] = R
            st, j = api("PUT", f"/repos/{repo}/contents/{urllib.parse.quote(rel)}", token, body, timeout=30)
            if st in (200, 201): state[rel] = L; res["up"] += 1
            else: res["fail"] += 1; res.setdefault("last_status", st)
    try:
        with open(state_path + ".tmp", "w", encoding="utf-8") as f: json.dump(state, f)
        os.replace(state_path + ".tmp", state_path)
    except OSError: pass
    return res

def main():
    repo = os.environ.get("CHIEN_RECORDS_REPO", "").strip(); token = os.environ.get("CHIEN_RECORDS_TOKEN", "").strip()
    if not repo or not token or repo.count("/") != 1: return 0
    cfg = load_cfg(); out_dir = os.environ.get("THEOPTION_OUT") or cfg.get("out") or os.path.join(HERE, "out")
    if not os.path.isdir(out_dir): return 0
    lock = os.path.join(HERE, "sync.lock")
    try:
        if time.time() - os.stat(lock).st_mtime < LOCK_S: return 0
    except OSError: pass
    try:
        open(lock, "w").write(str(os.getpid()))
        res = sync(out_dir, repo, token, role_of(cfg), os.path.join(HERE, "sync_state.json"))
        line = time.strftime("%Y-%m-%dT%H:%M:%S") + " " + role_of(cfg) + " " + json.dumps(res, ensure_ascii=False)
        print("sync:", line); logp = os.path.join(HERE, "sync_last.txt")
        try:
            if os.path.exists(logp) and os.path.getsize(logp) > 200_000: os.remove(logp)
            open(logp, "a", encoding="utf-8").write(line + "\n")
        except OSError: pass
        return 0 if not res.get("error") and not res["fail"] else 1
    finally:
        try: os.remove(lock)
        except OSError: pass

if __name__ == "__main__": sys.exit(main())
