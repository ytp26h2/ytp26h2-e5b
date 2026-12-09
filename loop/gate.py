"""出題關卡：一題四選一克漏字「可作答且正解唯一」才放行。

兩層：
  規則層（不用 AI）：格式、答案在選項中、題幹洩漏答案、只靠詞性就能答。
  LLM 層（選用）  ：不給正解，請模型列出所有填得通的選項；不等於 {正解} 就擋下。
回傳 dict：{"pass": bool, "reasons": [中文理由], "layers": {"rule": [...], "llm": [...] 或 None}, "llm_raw": str 或 None}
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_LEX = None


def _lex():
    global _LEX
    if _LEX is None:
        with open(os.path.join(ROOT, "data", "pos_lexicon.json"), encoding="utf-8") as f:
            raw = json.load(f)
        _LEX = {"ed_adj": set(raw["ed_adjectives"]), "pos": {}}
        for pos in ("verb", "noun", "adj", "adv"):
            for w in raw[pos]:
                _LEX["pos"].setdefault(w, set()).add(pos)
    return _LEX


def words(s):
    return re.findall(r"[a-z']+", s.lower())


def guess_pos(option):
    """回傳可能的詞性集合；空集合代表不知道。多字選項視為片語。"""
    ws = words(option)
    if len(ws) != 1:
        return {"phrase"} if ws else set()
    w, lex = ws[0], _lex()
    if w in lex["pos"]:
        return set(lex["pos"][w])
    if w in lex["ed_adj"]:
        return {"adj", "verb"}
    for suf, pos in (("ly", {"adv"}), ("ness", {"noun"}), ("tion", {"noun"}), ("sion", {"noun"}),
                     ("ment", {"noun"}), ("ity", {"noun"}), ("ship", {"noun"}),
                     ("ous", {"adj"}), ("ful", {"adj"}), ("less", {"adj"}), ("able", {"adj"}),
                     ("ible", {"adj"}), ("ive", {"adj"}), ("al", {"adj"}), ("ic", {"adj"}),
                     ("ize", {"verb"}), ("ify", {"verb"}), ("ed", {"verb"})):
        if w.endswith(suf) and len(w) > len(suf) + 2:
            return set(pos)
    return set()


def same_root(a, b):
    """兩個字是否同字根：完全相同（至少 4 個字母），或共同開頭至少 5 個字母。"""
    if len(a) < 4 or len(b) < 4:
        return False
    if a == b:
        return True
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n >= 5


def rule_layer(item):
    reasons = []
    stem = str(item.get("stem", ""))
    opts = [str(o).strip() for o in item.get("options", [])]
    ans = str(item.get("answer", "")).strip()
    if stem.count("___") != 1:
        reasons.append("格式：題幹必須剛好一個空格")
    if len(opts) != 4 or any(not o for o in opts):
        reasons.append(f"格式：必須是 4 個非空選項（現在 {len(opts)} 個）")
    if len({o.lower() for o in opts}) != len(opts):
        reasons.append("格式：選項重複")
    if ans not in opts:
        reasons.append("格式：標示的正解不在選項中")
        return reasons                      # 後面的檢查都需要正解在選項裡
    stem_words = words(stem.replace("___", " "))
    for aw in words(ans):
        hit = [sw for sw in stem_words if same_root(aw, sw)]
        if hit:
            reasons.append(f"洩漏答案：題幹的 {hit[0]} 和正解 {ans} 同字根")
            break
    ans_pos = guess_pos(ans)
    if ans_pos:
        others = [guess_pos(o) for o in opts if o != ans]
        incompatible = sum(1 for p in others if p and not (p & ans_pos))
        compatible = sum(1 for p in others if p & ans_pos)
        if incompatible >= 2 and compatible == 0:
            reasons.append("靠詞性可答：沒有任何干擾選項和正解同詞性")
    return reasons


CHECKS = [("格式", "題幹一個空格、四個不重複的非空選項、正解在選項中"),
          ("洩漏答案", "題幹裡沒有和正解同字根的字"),
          ("靠詞性可答", "至少有一個干擾選項和正解同詞性")]


def explain(item):
    """逐項列出規則層做了哪些檢查、結果如何。介面用它把「為什麼放行／擋下」攤開給使用者看。"""
    reasons = rule_layer(item)
    out = []
    for key, what in CHECKS:
        hit = [r for r in reasons if r.startswith(key)]
        out.append({"check": key, "what": what, "ok": not hit, "detail": "；".join(hit)})
    out.append({"check": "正解唯一、正解沒標錯", "what": "需要懂語意，規則層做不到；接上 LLM 層才會檢查", "ok": None,
                "detail": "這一項目前沒有把關"})
    return out


LLM_PROMPT = """You are checking a 4-option English cloze item for A2-B1 learners.
Sentence: {stem}
Options: {options}
For each option, decide whether filling the blank with it gives a sentence that is grammatical AND natural in meaning.
Reply with JSON only, no other text: {{"fits": [the options that fit, copied exactly]}}"""


def parse_fits(text, options):
    m = re.search(r"\{.*\}", text, re.S)
    data = json.loads(m.group(0))
    low = {o.lower(): o for o in options}
    return [low[str(x).strip().lower()] for x in data["fits"] if str(x).strip().lower() in low]


def llm_layer(item, llm_fn):
    """llm_fn(prompt) -> 文字。選項照字母排序，不透露哪個是正解。"""
    opts = sorted(item["options"], key=str.lower)
    raw = llm_fn(LLM_PROMPT.format(stem=item["stem"], options=json.dumps(opts, ensure_ascii=False)))
    fits = parse_fits(raw, opts)
    ans, reasons = item["answer"], []
    extra = [o for o in fits if o != ans]
    if ans not in fits:
        reasons.append(f"正解有疑：模型認為標示的正解 {ans} 填不通" + (f"，填得通的是 {'、'.join(extra)}" if extra else ""))
    elif extra:
        reasons.append(f"正解不唯一：模型認為 {'、'.join(extra)} 也填得通")
    return reasons, raw


def check(item, llm_fn=None):
    rule = rule_layer(item)
    out = {"pass": not rule, "reasons": list(rule), "layers": {"rule": rule, "llm": None}, "llm_raw": None}
    if llm_fn is not None and not any(r.startswith("格式") for r in rule):
        try:
            llm_reasons, raw = llm_layer(item, llm_fn)
            out["layers"]["llm"], out["llm_raw"] = llm_reasons, raw
            out["reasons"] += llm_reasons
        except Exception as e:                       # 模型出錯不當掉：保守擋下並寫明原因
            out["layers"]["llm"] = [f"LLM 層失敗（{type(e).__name__}），保守擋下"]
            out["reasons"] += out["layers"]["llm"]
        out["pass"] = not out["reasons"]
    return out
