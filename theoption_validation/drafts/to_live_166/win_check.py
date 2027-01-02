# 本物の Windows で 1 回だけ動かす確かめ。使い方: 1.66 の to_live.py と同じフォルダ(本番とは別の、空のフォルダ)に置き、 python win_check.py(1 行で動かす道具は w.ps1)。
# タスクから動いた時の仮の置き場まで見たい時は、同じ行を 1 回だけのタスクでも動かす。最後の行が「全部 OK」なら合格。その 1 つ上の「まとめ」の行を控える。
# 鍵・業者・Discord・本番の記録には触らない。このファイルと同じフォルダの中に作った仮のフォルダだけで試し、終わりに消す(機械の仮の置き場には、0 バイトの印を 1 つ作って消す)。main() は呼ばない。
import os, sys
hasattr(sys.stdout, "reconfigure") and sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # 結果をファイルに落とす時も、日本語で落ちない
for k in [k for k in os.environ if k.startswith(("THEOPTION_", "CHIEN_"))]: del os.environ[k]      # 鍵も知らせの宛先も見えなくする
import asyncio, atexit, ctypes, datetime as dt, glob, json, shutil, tempfile, time, zlib
import to_live as L
W = os.name == "nt"; ng = []
def show(name, ok, more=""): print("OK " if ok else "NG ", name, more); ok or ng.append(name)
def err(f):
    try: f(); return None
    except OSError as e: return (e.errno, getattr(e, "winerror", None))
class Hold:
    """ほかのプログラムが開いている形。share: 1 = 読むのは許す(Excel)、3 = 読み書きを許す(Python・PowerShell の多く)、7 = 消すのも許す(ウイルス対策の多く)、0 = 何も許さない"""
    def __init__(s, p, share): s.p, s.share = p, share
    def __enter__(s):
        f = ctypes.windll.kernel32.CreateFileW; f.restype = ctypes.c_void_p; s.h = f(ctypes.c_wchar_p(s.p), 0x80000000, s.share, None, 3, 0x80, None); assert s.h != ctypes.c_void_p(-1).value
    def __exit__(s, *a): ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(s.h))
class Q:
    rows = []
    def write(s, *a): s.rows.append(a)
    def say(s, *a): pass
out = tempfile.mkdtemp(prefix="wincheck_", dir=os.path.dirname(os.path.abspath(__file__))); j = os.path.join(out, "x.json"); c = os.path.join(out, "live_entries_real.csv")
mk = os.path.join(tempfile.gettempdir(), f"theoption_{zlib.crc32(os.path.abspath(out).encode('utf-8'))}_demo_2000-01-01_0000.lock")      # 下の 4 で to_live が作る印(この試しだけの名前。本番の印とは重ならない)
def clean():      # 途中で止まっても、自分の印と仮のフォルダは消す
    for f in (lambda: os.remove(mk), lambda: shutil.rmtree(out, ignore_errors=True)):
        try: f()
        except OSError: pass
atexit.register(clean)
print("版", L.VERSION, "Python", sys.version.split()[0], "| 仮の置き場", tempfile.gettempdir(), "| TEMP", os.environ.get("TEMP"), "| UTF8", sys.flags.utf8_mode)
# 1 行の終わりと中身
L.append_csv(c, ["a", "b"], [1, "日本"]); L.append_csv(c, ["a", "b"], [2, "x"]); show("csv の中身", open(c, "rb").read() == "a,b\r\n1,日本\r\n2,x\r\n".encode("utf-8"))
p = os.path.join(out, "l.jsonl"); L.Log(p).write("k", "日本"); b = open(p, "rb").read(); show("jsonl の行の終わり", b.endswith(b"}\r\n" if W else b"}\n") and b.count(b"\n") == 1 and "日本".encode("utf-8") in b)
# 2 置き換え
t = time.perf_counter(); L.write_json(j, {"n": 0}, 5, True); ms = (time.perf_counter() - t) * 1000; show("置き換えで書く", json.load(open(j)) == {"n": 0} and not os.path.exists(j + ".tmp"), f"{ms:.0f} ミリ秒(ディスクに落ちるまで待つ)")
if W:
    for share, what in ((3, "読み書きを許す"), (7, "消すのも許す")):
        with Hold(j, share): t = time.perf_counter(); e = err(lambda: L.write_json(j, {"n": share}, 5, True)); s = time.perf_counter() - t
        show(f"状態の json を {what} 形で開かれている時", e is None and json.load(open(j)) == {"n": share}, f"{s:.2f} 秒、.tmp の残り {os.path.exists(j + '.tmp')}")
    with Hold(j, 3): open(j + ".q", "w").close(); print("    その時の os.replace の失敗(errno, winerror):", err(lambda: os.replace(j + ".q", j)))
    for share, what in ((1, "読むのだけ許す(Excel)"), (0, "何も許さない")):
        n = open(c, "rb").read()
        with Hold(c, share): e = err(lambda: L.append_csv(c, ["a", "b"], [9, "z"])); L.HELD = []; L.append_csv(c, ["a", "b"], [3, "後"]); held, L.HELD = L.HELD, None
        ok = e is not None and e[0] == 13 and len(held) == 1 and open(c, "rb").read() == n; held and held[0][1](c); show(f"csv を {what} 形で開かれている時は覚えておく", ok and open(c, "rb").read() == n + "3,後\r\n".encode("utf-8"), str(e))
# 3 _b を元へ移す
bb = c[:-4] + "_b.csv"; open(bb, "wb").write(b"a,b\r\n7,b\r\n")
if W:
    for q in (c, bb):
        with Hold(q, 1): L.unite_b(out)
        show("開かれている間は _b に残す(" + os.path.basename(q) + ")", os.path.getsize(bb) > 0 and not glob.glob(bb + ".*"))
L.unite_b(out); show("_b を本体に移す", open(c, "rb").read().endswith(b"7,b\r\n") and os.path.getsize(bb) == 0 and not glob.glob(bb + ".*"))
# 4 二重の発注を防ぐ印
legs = [{"_day": dt.date(2000, 1, 1), "entry": "00:00", "id": "TEST"}]; r = [L.take_slot(out, "demo", legs, Q()) for _ in range(2)]
k = glob.glob(os.path.join(glob.escape(out), "_diag", "locks", "*")); show("印は 2 か所、2 回目は止まる", r == [True, False] and os.path.exists(mk) and len(k) == 1)
if os.path.exists(mk):
    os.remove(mk); show("仮の置き場の印だけ消えても止まる", L.take_slot(out, "demo", legs, Q()) is False)
    if len(k) == 1: os.remove(k[0]); show("記録のフォルダの印だけ消えても止まる", L.take_slot(out, "demo", legs, Q()) is False)
# 5 一覧の読み方(この機械の中だけ)
import websockets
async def serve(ws):
    await ws.send('{"type": "ready"}'); await ws.recv()
    for i in range(20): await asyncio.sleep((0.5, 0.49, 0.51, 0.0)[i % 4]); await ws.send(json.dumps({"n": i}))
    await ws.wait_closed()
async def go():
    done = lambda fr: fr[-1].get("n") == 19; done.poll = 0.5
    async with websockets.serve(serve, "127.0.0.1", 0) as s: return await L.scan_contracts(f"ws://127.0.0.1:{list(s.sockets)[0].getsockname()[1]}", "x", 15, done)
wv = getattr(websockets, "__version__", "?"); show("0.5 秒ごとに見ても、抜けも入れ替わりも無い", [f.get("n") for f in asyncio.run(go())] == [None] + list(range(20)), "websockets " + wv)
print(f"まとめ: 版 {L.VERSION} / Python {sys.version.split()[0]} / websockets {wv} / ディスク待ち {ms:.0f} ミリ秒 / 仮の置き場 {tempfile.gettempdir()}")
print("全部 OK" if not ng else "NG: " + " / ".join(ng))      # 片付けは、この行の後(atexit の clean)。片付けでつまずいても、結果の行は出る
