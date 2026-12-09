#!/usr/bin/env python3
"""題庫過關卡。不加參數只跑規則層並印報告；加 --llm 會對每一題跑 LLM 層並把結果存成快取，
之後 app.py / cli.py 啟動時會一併套用。用法：python tools/build_bank.py [--llm]"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from loop import bank, gate, llm

if "--llm" in sys.argv:
    if not llm.configured():
        sys.exit("沒有設定 .env 的 LLM_PROVIDER / LLM_MODEL / LLM_API_KEY")
    cache = bank.load_cache()
    for it in bank.load_candidates():
        r = gate.check(it, llm.ask)
        if r["layers"]["llm"] is not None:
            cache[bank.item_key(it)] = {"id": it["id"], "reasons": r["layers"]["llm"], "raw": r["llm_raw"], "model": llm.describe()}
    json.dump(cache, open(bank.CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
passed, report = bank.build()
for r in report:
    print(r["id"], r["verdict"], "；".join(r["reasons"]), "" if r["llm_checked"] else "（LLM 層未跑）")
print(f"候選 {len(report)} 題，放行 {len(passed)} 題")
