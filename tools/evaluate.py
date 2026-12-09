#!/usr/bin/env python3
"""把樣本庫裡的樣本送進三個關卡，印出實測結果（和網頁「實測」頁同一份計算）。
用法：python3 tools/evaluate.py            印摘要，結果存到 tests/results/lab.json
      python3 tools/evaluate.py --pack     另外寫出資料包 score.py 吃的輸出檔（tests/results/pack_*.json）
先跑過 python3 tools/build_db.py 才有樣本庫。"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from loop import gate, grammar, lab, store

OUT = os.path.join(ROOT, "tests", "results")


def main():
    r = lab.run()
    if not r["available"]:
        sys.exit("樣本庫還沒建立，請先執行 python3 tools/build_db.py")
    os.makedirs(OUT, exist_ok=True)
    json.dump(r, open(os.path.join(OUT, "lab.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    f = lambda a: f"{a[0]}/{a[1]}"
    print("| 關卡 | 指標 | 調整用 P | 報數字用 X | 自建 |\n|---|---|---|---|---|")
    c, s, e, g = r["cloze"], r["sentence"], r["essay"], r["guard"]
    print(f"| 出題關卡 | 有問題的題目，擋下 | {f(c['P']['caught'])} | {f(c['X']['caught'])} | {f(c['own']['caught'])} |")
    print(f"| 出題關卡 | 沒問題的題目，誤擋 | {f(c['P']['false_alarm'])} | {f(c['X']['false_alarm'])} | {f(c['own']['false_alarm'])} |")
    print(f"| 回饋關卡（句子） | 標註的錯，抓到 | {f(s['P']['caught'])} | {f(s['X']['caught'])} | — |")
    print(f"| 回饋關卡（句子） | 沒有錯的句子，被指出錯 | {f(s['P']['false_alarm'])} | {f(s['X']['false_alarm'])} | — |")
    print(f"| 回饋關卡（句子） | 修正句再檢查，不再指出錯 | {f(g['P']['stable'])} | {f(g['X']['stable'])} | — |")
    print(f"| 回饋關卡（作文） | 兩兩比較，順序正確 | {f(e['P']['order'])} | {f(e['X']['order'])} | — |")
    print(f"| 回饋關卡（作文） | 標註的錯，抓到 | {f(e['P']['caught'])} | {f(e['X']['caught'])} | — |")
    if "--pack" in sys.argv:
        a = [{"id": x["id"], "accept": gate.check(x["payload"])["pass"]} for x in store.rows("cloze") if x["source"] != "own"]
        b = [{"id": x["payload"]["dialog"], "turn": x["payload"]["turn"], "span": d["span"], "correction": d["correction"]}
             for x in store.rows("sentence") for d in grammar.detect(x["text"])]
        cc = [{"id": x["id"], "score": grammar.score(x["text"]),
               "errors": [{"span": d["span"], "correction": d["correction"]} for d in grammar.detect(x["text"])]} for x in store.rows("essay")]
        for name, data in (("A", a), ("B", b), ("C", cc)):
            json.dump(data, open(os.path.join(OUT, f"pack_{name}_output.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("\n已寫出 tests/results/pack_A_output.json、pack_B_output.json、pack_C_output.json，可以交給資料包的 score.py。")


if __name__ == "__main__":
    main()
