#!/usr/bin/env python3
"""閉環紀錄：同一題分別答錯、答對，印出下一題是否不同；再走一段連續的四輪。
用法：python tools/two_rounds.py"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from loop.session import Session


def play(script):
    """script：每輪 'R'（選正解）或 'W'（選打亂後的第一個錯誤選項）。"""
    s, rows = Session(), []
    for step in script:
        q, ans = s.question(), s.current["answer"]
        choice = ans if step == "R" else [o for o in q["options"] if o != ans][0]
        r = s.answer(choice)
        rows.append({"題目": f"{q['id']}（{q['skill']} {q['level']}）", "作答": choice, "結果": "答對" if r["correct"] else "答錯",
                     "回饋": r["feedback"], "下一題": f"{r['next']['id']}（{r['next']['skill']} {r['next']['level']}）", "為什麼": r["next"]["why"]})
    return rows


def table(rows):
    print("| 輪 | 題目 | 作答 | 結果 | 回饋 | 下一題 | 為什麼是這題 |\n|---|---|---|---|---|---|---|")
    for i, r in enumerate(rows, 1):
        print(f"| {i} | {r['題目']} | {r['作答']} | {r['結果']} | {r['回饋']} | {r['下一題']} | {r['為什麼']} |")


wrong, right = play("W"), play("R")
print("## 同一題，答錯與答對各一次\n"); table(wrong + right)
same = wrong[0]["下一題"] == right[0]["下一題"]
print(f"\n兩次的下一題{'相同（不是閉環）' if same else '不同'}：答錯 → {wrong[0]['下一題']}；答對 → {right[0]['下一題']}\n")
seq = play("WRRW")
print("## 連續四輪（錯、對、對、錯）\n"); table(seq)
json.dump({"same_first_question": {"wrong": wrong, "right": right, "next_differs": not same}, "four_rounds": seq},
          open(os.path.join(ROOT, "tests", "results", "two_rounds.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
sys.exit(1 if same else 0)
