#!/usr/bin/env python3
"""把樣本匯入樣本庫 data/samples.db。

用法：python3 tools/build_db.py [資料包資料夾]
  資料包資料夾預設是 repo 根目錄下的 pack/：把《進階練習資料包》解開後，整個資料夾改名為 pack 放進來
  （pack/ 已經寫在 .gitignore，不會進 repo）。
  沒有資料包時只匯入自建樣本 tests/planted.json，練習與關卡檢查照常可用。
"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from loop import store

# 這個專案的分法：資料包的 P 拿來調整關卡；X 與自建樣本只拿來報數字。
ROLE = {"own": "報數字用", "P": "調整用", "X": "報數字用"}


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main():
    pack = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "pack")
    data = os.path.join(pack, "data")
    if os.path.exists(store.DB):
        os.remove(store.DB)
    con = store.connect()
    n = 0
    for it in load(os.path.join(ROOT, "tests", "planted.json")):
        store.add(con, id=it["id"], kind="cloze", source="own", role=ROLE["own"], known=it["known"], flaw_type=it["flaw_type"],
                  note=it["note_zh"] if it["known"] == "有問題" else "", text=it["stem"] + " " + " ".join(it["options"]),
                  payload={"stem": it["stem"], "options": it["options"], "answer": it["answer"]}); n += 1
    if not os.path.exists(os.path.join(data, "A_input.json")):
        con.commit(); con.close()
        print(f"找不到資料包（{data}）。只匯入自建樣本 {n} 筆。"); return
    ans = {a["id"]: a for a in load(os.path.join(data, "A_answers.json"))}
    for it in load(os.path.join(data, "A_input.json")):
        a = ans[it["id"]]
        store.add(con, id=it["id"], kind="cloze", source=a["set"], role=ROLE[a["set"]],
                  known="有問題" if a["label"] == "flawed" else "沒問題", flaw_type=a.get("flaw_type"),
                  note=a.get("note", "") if a["label"] == "flawed" else "", text=it["stem"] + " " + " ".join(it["options"]),
                  payload={"stem": it["stem"], "options": it["options"], "answer": it.get("answer", "")}); n += 1
    ans = {a["id"]: a for a in load(os.path.join(data, "B_answers.json"))}
    for d in load(os.path.join(data, "B_input.json")):
        a, prev = ans[d["id"]], ""
        for t in d["turns"]:
            if t["speaker"] != "learner":
                prev = t["text"]; continue
            errs = [e for e in a["errors"] if e["turn"] == t["turn"]]
            store.add(con, id=f"{d['id']}#{t['turn']}", kind="sentence", source=a["set"], role=ROLE[a["set"]],
                      known="有問題" if errs else "沒問題", flaw_type="、".join(sorted({e["type"] for e in errs})) or None,
                      note="；".join(f"{e['span']} → {e['correction']}" for e in errs), text=t["text"],
                      payload={"dialog": d["id"], "turn": t["turn"], "scenario": d["scenario"], "cefr": d["cefr"],
                               "prompt": prev, "text": t["text"], "errors": errs}); n += 1
    ans = {a["id"]: a for a in load(os.path.join(data, "C_answers.json"))}
    for e in load(os.path.join(data, "C_input.json")):
        a = ans[e["id"]]
        store.add(con, id=e["id"], kind="essay", source=a["set"], role=ROLE[a["set"]], known="有問題" if a["n_errors"] else "沒問題",
                  flaw_type=None, note=f"{a['n_errors']} 個錯", text=e["text"],
                  payload={"title": e["title"], "text": e["text"], "base_id": a["base_id"], "n_errors": a["n_errors"],
                           "errors": a["errors"]}); n += 1
    con.commit(); con.close()
    print(f"樣本庫建立完成：{store.DB}，共 {n} 筆")
    for r in store.summary():
        print(f"  {r['kind']:9s} {r['source']:4s} {r['role']}  {r['known']}  {r['n']} 筆")


if __name__ == "__main__":
    main()
