#!/usr/bin/env python3
"""用假模型檢查 LLM 層的接線（不需要金鑰、不產生任何驗證數字）。
用法：python tests/test_plumbing.py"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from loop import gate

item = {"stem": "He ___ the door.", "options": ["closed", "shut", "ate", "sang"], "answer": "closed"}
fake = lambda fits: (lambda prompt: "Sure.\n" + json.dumps({"fits": fits}))
assert gate.check(item, fake(["closed"]))["pass"] is True
r = gate.check(item, fake(["closed", "shut"])); assert not r["pass"] and "不唯一" in r["reasons"][0]
r = gate.check(item, fake(["shut"])); assert not r["pass"] and "正解有疑" in r["reasons"][0]
r = gate.check(item, lambda p: "not json"); assert not r["pass"] and "LLM 層失敗" in r["reasons"][0]
def boom(p): raise TimeoutError()
assert not gate.check(item, boom)["pass"]
assert "closed" in gate.LLM_PROMPT.format(stem="x", options=json.dumps(sorted(item["options"])))
print("LLM 層接線正常（假模型 5 項檢查通過）")
