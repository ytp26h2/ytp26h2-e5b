"""出題面向（出）：題庫。候選題先過出題關卡，只有放行的題目才會出給學習者。"""
import hashlib, json, os, random
from . import gate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = ["verb", "adj", "noun", "phrasal"]          # 固定順序，選下一題時用
SKILL_ZH = {"verb": "動詞", "adj": "形容詞", "noun": "名詞", "phrasal": "片語動詞"}
LEVELS = ["A2", "B1"]
CACHE = os.path.join(ROOT, "data", "llm_gate_cache.json")


def load_candidates(path=None):
    path = path or os.path.join(ROOT, "data", "candidates.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def item_key(item):
    s = json.dumps([item["stem"], item["options"], item["answer"]], ensure_ascii=False)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def load_cache():
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def build(candidates=None):
    """回傳 (放行的題目, 關卡報告)。規則層每次都跑；LLM 層用 tools/build_bank.py --llm 事先跑好的快取。"""
    candidates = candidates or load_candidates()
    cache = load_cache()
    passed, report = [], []
    for it in candidates:
        r = gate.check(it)
        llm_reasons = cache.get(item_key(it), {}).get("reasons")
        reasons = r["reasons"] + (llm_reasons or [])
        if it.get("draft") and llm_reasons is None and not reasons:
            # 自我抽驗後加的出題政策（不是改關卡）：AI 草稿沒經過 LLM 層複核就不出給學習者
            reasons = ["出題政策：AI 草稿尚未經 LLM 層複核，暫不出題"]
        ok = not reasons
        report.append({"id": it["id"], "verdict": "放行" if ok else "擋下", "reasons": reasons,
                       "llm_checked": llm_reasons is not None})
        if ok:
            passed.append(it)
    return passed, report


def shuffled_options(item):
    """選項順序固定打亂（同一題每次順序相同，正解不會永遠在第一個）。"""
    opts = list(item["options"])
    random.Random(item["id"]).shuffle(opts)
    return opts
