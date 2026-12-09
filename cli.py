#!/usr/bin/env python3
"""文字版克漏字閉環：出一題 → 作答 → 回饋 → 依回饋出下一題。
用法：python cli.py            互動模式（輸入 1-4，q 離開）
      python cli.py --gate     只印題庫的關卡報告"""
import sys
from loop import bank
from loop.session import Session


def gate_report():
    passed, report = bank.build()
    for r in report:
        print(r["id"], r["verdict"], "；".join(r["reasons"]), "" if r["llm_checked"] else "（LLM 層未跑）")
    print(f"候選 {len(report)} 題，放行 {len(passed)} 題")


def main():
    if "--gate" in sys.argv:
        return gate_report()
    s = Session()
    while True:
        q = s.question()
        print(f"\n第 {q['round']} 題｜{q['skill']} {q['level']}｜{q['id']}\n為什麼是這題：{q['why']}\n{q['stem']}")
        for i, o in enumerate(q["options"], 1):
            print(f"  {i}. {o}")
        raw = input("你的答案（1-4，q 離開）：").strip()
        if raw == "q":
            break
        choice = q["options"][int(raw) - 1] if raw in {"1", "2", "3", "4"} else raw
        r = s.answer(choice)
        if not r["accepted"]:
            print(r["message"]); continue
        print("回饋：" + r["feedback"])


if __name__ == "__main__":
    main()
