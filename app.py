#!/usr/bin/env python3
"""錯哪練哪（示範專案進階版）網頁伺服器。只用 Python 標準函式庫。
用法：python3 app.py   然後開 http://127.0.0.1:8000   （換埠：PORT=8080 python3 app.py）

頁面：
  /        克漏字練習（閉環一：答錯哪一種詞類，下一題再練同一種）
  /write   句子寫作（閉環二：錯在哪一類文法，下一題再練同一類）
  /gate    出題關卡檢查：選一筆樣本或自己輸入一題，看關卡擋不擋、為什麼
  /lab     實測：三個關卡在整個樣本庫上抓到幾筆、誤判幾筆、漏掉哪些
"""
import json, os, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from loop import bank, gate, grammar, lab, llm, store, writing
from loop.session import Session

ROOT = os.path.dirname(os.path.abspath(__file__))
BANK, REPORT = bank.build()
SESSIONS, WSESSIONS = {}, {}
PAGES = {"/": "index.html", "/index.html": "index.html", "/gate": "gate.html", "/write": "write.html", "/lab": "lab.html"}
SRC_ZH = {"own": "自建樣本（報數字用）", "P": "資料包 P（調整用）", "X": "資料包 X（報數字用）"}
_LAB = None


def load_cases():
    """出題關卡檢查頁的樣本清單：樣本庫裡所有克漏字樣本。樣本庫還沒建時，只列自建的 10 筆。"""
    if store.available():
        return [{"group": SRC_ZH[r["source"]], "id": r["id"], "known": r["known"], "note": r["note"] or "", **r["payload"]}
                for r in sorted(store.rows("cloze"), key=lambda r: ("own", "P", "X").index(r["source"]))]
    with open(os.path.join(ROOT, "tests", "planted.json"), encoding="utf-8") as f:
        return [{"group": SRC_ZH["own"], "id": it["id"], "stem": it["stem"], "options": it["options"], "answer": it["answer"],
                 "known": it["known"], "note": it["note_zh"] if it["known"] == "有問題" else ""} for it in json.load(f)]


def lab_result(refresh=False):
    global _LAB
    if _LAB is None or refresh:
        _LAB = lab.run()
        _LAB["llm"] = llm.describe()
    return _LAB


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in PAGES:
            with open(os.path.join(ROOT, "static", PAGES[path]), "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if path == "/static/site.css":
            with open(os.path.join(ROOT, "static", "site.css"), "rb") as f:
                return self._send(200, f.read(), "text/css; charset=utf-8")
        if path == "/api/cases":
            return self._send(200, load_cases())
        if path == "/api/gate":
            return self._send(200, {"passed": len(BANK), "report": REPORT})
        if path == "/api/lab":
            return self._send(200, lab_result("refresh" in self.path))
        self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
        except ValueError:
            return self._send(400, {"error": "JSON 格式錯誤"})
        if self.path == "/api/start":
            sid = uuid.uuid4().hex
            SESSIONS[sid] = Session(BANK)
            return self._send(200, {"sid": sid, "question": SESSIONS[sid].question()})
        if self.path == "/api/answer":
            s = SESSIONS.get(body.get("sid"))
            if not s:
                return self._send(400, {"error": "找不到這一輪練習，請重新整理頁面"})
            r = s.answer(str(body.get("choice", "")))
            r["history"] = s.state["history"]
            return self._send(200, r)
        if self.path == "/api/check":
            item = {"stem": str(body.get("stem", "")), "options": [str(o) for o in body.get("options", [])],
                    "answer": str(body.get("answer", ""))}
            r = gate.check(item)
            checks = gate.explain(item)
            near = [{"id": s["id"], "known": s["known"], "note": s["note"], "stem": s["payload"]["stem"], "score": s["score"]}
                    for s in store.similar(item["stem"] + " " + " ".join(item["options"]), "cloze", 3, exclude_id=body.get("id"))]
            return self._send(200, {"verdict": "放行" if r["pass"] else "擋下", "reasons": r["reasons"], "checks": checks,
                                    "layer": "規則層", "similar": near})
        if self.path == "/api/write/start":
            sid = uuid.uuid4().hex
            WSESSIONS[sid] = writing.WritingSession()
            return self._send(200, {"sid": sid, "question": WSESSIONS[sid].question()})
        if self.path == "/api/write/answer":
            s = WSESSIONS.get(body.get("sid"))
            if not s:
                return self._send(400, {"error": "找不到這一輪練習，請重新整理頁面"})
            return self._send(200, s.answer(str(body.get("text", ""))))
        if self.path == "/api/sentence":
            text = str(body.get("text", ""))
            ok, msg = writing.judge_input(text)
            if not ok:
                return self._send(200, {"accepted": False, "message": msg})
            raw = grammar.detect(text)
            kept, dropped = writing.guard(text, raw)
            return self._send(200, {"accepted": True, "findings": kept, "dropped": dropped, "score": max(0, 100 - 6 * len(kept)),
                                    "corrected": grammar.apply(text, kept)})
        self._send(404, {"error": "not found"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"題庫：候選 {len(REPORT)} 題，出題關卡放行 {len(BANK)} 題。")
    print("樣本庫：" + ("已建立" if store.available() else "還沒建立（先跑 python3 tools/build_db.py；不建也能練習）"))
    print(f"開 http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
