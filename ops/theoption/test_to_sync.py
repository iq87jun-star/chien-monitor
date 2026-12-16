"""to_sync.py のテスト(GitHub は記憶の中の偽物)。"""
import base64, json, os, time
import pytest
import to_sync as S

class Fake:
    def __init__(self): self.files = {}; self.calls = []; self.empty = False
    def __call__(self, method, path, token, body=None, timeout=20):
        self.calls.append((method, path)); assert token == "tok"
        if "/git/trees/" in path:
            if self.empty and not self.files: return 409, {"message": "Git Repository is empty."}
            return 200, {"tree": [{"path": p, "type": "blob", "sha": S.blob_sha(d), "size": len(d)} for p, d in self.files.items()]}
        if "/git/blobs/" in path:
            sha = path.rsplit("/", 1)[1]
            for d in self.files.values():
                if S.blob_sha(d) == sha: return 200, {"content": base64.b64encode(d).decode()}
            return 404, None
        if method == "PUT" and "/contents/" in path:
            import urllib.parse
            rel = urllib.parse.unquote(path.split("/contents/", 1)[1]); cur = self.files.get(rel)
            if (cur is None) != ("sha" not in body) or (cur is not None and S.blob_sha(cur) != body["sha"]): return 409, None
            self.files[rel] = base64.b64decode(body["content"]); return (201 if cur is None else 200), {}
        return 400, None

def w(d, rel, text, age=0):
    p = os.path.join(str(d), *rel.split("/")); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(text.encode())
    if age: t = time.time() - age; os.utime(p, (t, t))
def r(d, rel): return open(os.path.join(str(d), *rel.split("/")), "rb").read().decode()
def run(d, fake, role, st): return S.sync(str(d), "o/r", "tok", role, str(st), api=fake)

def test_blob_sha_matches_git(): assert S.blob_sha(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"

def test_primary_uploads_and_standby_downloads(tmp_path):
    a, b, f = tmp_path / "a", tmp_path / "b", Fake(); a.mkdir(); b.mkdir()
    w(a, "live_entries_real.csv", "x\n1\n"); w(a, "_diag/heartbeat_primary.json", '{"host": "pc", "t": "2026-12-13T01:00:00Z"}')
    assert run(a, f, "primary", tmp_path / "sa")["up"] == 2 and set(f.files) == {"live_entries_real.csv", S.HB}
    assert run(b, f, "standby", tmp_path / "sb")["down"] == 2 and r(b, "live_entries_real.csv") == "x\n1\n"
    assert run(a, f, "primary", tmp_path / "sa") == {"up": 0, "down": 0, "fail": 0, "skip": 0}     # 変化が無ければ何もしない
    w(b, "standby/preflight_log.csv", "s\n"); w(b, "stray.csv", "no\n")
    res = run(b, f, "standby", tmp_path / "sb"); assert res["up"] == 1 and "standby/preflight_log.csv" in f.files and "stray.csv" not in f.files   # 予備は standby/ だけ送る
    assert run(a, f, "primary", tmp_path / "sa")["down"] == 1 and r(a, "standby/preflight_log.csv") == "s\n"

def test_three_way_and_conflict(tmp_path):
    a, b, f = tmp_path / "a", tmp_path / "b", Fake(); a.mkdir(); b.mkdir(); sa, sb = tmp_path / "sa", tmp_path / "sb"
    w(a, "t.csv", "v1"); run(a, f, "primary", sa); run(b, f, "standby", sb)
    f.files["t.csv"] = b"v2-remote"                                                        # 別の本番が書き換えた
    assert run(a, f, "primary", sa)["down"] == 1 and r(a, "t.csv") == "v2-remote"          # 手元が変わっていなければ受け取る
    w(a, "t.csv", "v3-local"); f.files["t.csv"] = b"v3-remote"
    assert run(a, f, "primary", sa)["up"] == 1 and f.files["t.csv"] == b"v3-local"         # 両方が変えた直下のファイルは本番の手元を優先
    w(b, "t.csv", "tampered"); assert run(b, f, "standby", sb)["down"] == 1 and r(b, "t.csv") == "v3-local"   # 予備は直下を送らず、受け取り直す

def test_heartbeat_newer_wins(tmp_path):
    a, f = tmp_path / "a", Fake(); a.mkdir(); sa = tmp_path / "sa"
    w(a, S.HB, '{"host": "pc", "t": "2026-12-13T01:00:00Z"}'); run(a, f, "primary", sa)
    w(a, S.HB, '{"host": "pc", "t": "2026-12-13T01:30:00Z"}'); f.files[S.HB] = b'{"host": "cloud", "t": "2026-12-13T01:40:00Z"}'
    assert run(a, f, "primary", sa)["down"] == 1 and '"cloud"' in r(a, S.HB)                # もう 1 台の印のほうが新しい → 受け取る(二重の発注の防止が見える)
    w(a, S.HB, '{"host": "pc", "t": "2026-12-13T02:00:00Z"}')
    assert run(a, f, "primary", sa)["up"] == 1 and b'"pc"' in f.files[S.HB]

def test_filters(tmp_path):
    a, f = tmp_path / "a", Fake(); a.mkdir()
    w(a, "probe_demo_1.jsonl", "p"); w(a, "ChienMT_log_1.csv", "m"); w(a, "live_real_old.jsonl", "o", age=30 * 86400); w(a, "old.csv", "c", age=30 * 86400)
    w(a, "big.csv", "x" * (S.MAX_BYTES + 1)); w(a, "note.exe", "e"); w(a, "参考記録_買えなかった脚.csv", "j")
    run(a, f, "primary", tmp_path / "sa"); assert set(f.files) == {"old.csv", "参考記録_買えなかった脚.csv"}
    f.files["probe_x.jsonl"] = b"z"; b = tmp_path / "b"; b.mkdir(); run(b, f, "standby", tmp_path / "sb"); assert not os.path.exists(b / "probe_x.jsonl")

def test_empty_repo_and_errors(tmp_path):
    a, f = tmp_path / "a", Fake(); a.mkdir(); f.empty = True; w(a, "x.csv", "1")
    assert run(a, f, "primary", tmp_path / "sa")["up"] == 1
    assert S.sync(str(a), "o/r", "tok", "primary", str(tmp_path / "sa"), api=lambda *a_, **k: (None, None)).get("error") == "tree"   # 通信の失敗は何もせず終わる

def test_caps_and_main_without_env(tmp_path, monkeypatch):
    a, f = tmp_path / "a", Fake(); a.mkdir()
    for i in range(S.MAX_UP + 5): w(a, f"f{i:03}.csv", str(i))
    res = run(a, f, "primary", tmp_path / "sa"); assert res["up"] == S.MAX_UP and res["skip"] == 5
    assert run(a, f, "primary", tmp_path / "sa")["up"] == 5                                 # 残りは次の回に送る
    monkeypatch.delenv("CHIEN_RECORDS_REPO", raising=False); monkeypatch.delenv("CHIEN_RECORDS_TOKEN", raising=False); assert S.main() == 0
    assert S.role_of({"role": "Standby"}) == "standby" and S.role_of({}) == "primary"

def test_heartbeat_newer_claim_wins(tmp_path):
    """v1.55: 本番の宣言の新しい印が、時刻の新しい印より優先される(切り替えがもう 1 台に必ず届く)。"""
    a, f = tmp_path / "a", Fake(); a.mkdir(); sa = tmp_path / "sa"
    w(a, S.HB, '{"host": "pc", "t": "2026-12-17T12:30:00Z", "claim_t": ""}'); f.files[S.HB] = b'{"host": "cloud", "t": "2026-12-17T12:00:00Z", "claim_t": "2026-12-17T12:00:00Z"}'
    assert run(a, f, "primary", sa)["down"] == 1 and '"cloud"' in r(a, S.HB)               # 古い本番は相手の宣言を受け取る(上書きしない)
    b, sb = tmp_path / "b", tmp_path / "sb"; b.mkdir(); w(b, S.HB, '{"host": "cloud", "t": "2026-12-17T12:05:00Z", "claim_t": "2026-12-17T12:00:00Z"}')
    f.files[S.HB] = b'{"host": "pc", "t": "2026-12-17T12:30:00Z", "claim_t": ""}'
    assert run(b, f, "primary", sb)["up"] == 1 and b'"cloud"' in f.files[S.HB]              # 宣言した側は自分の印を送る
    assert S.decide(S.HB, "x", "y", None, "standby", "2", "1", "2026", "") is None            # 予備は送らない
