"""句子寫作閉環：出一個寫作題 → 學習者寫一兩句 → 指出錯在哪一類（不直接給答案）→ 依錯誤類型出下一題。

三個面向在這裡各自對應：
  出題面向（出）：題目從 PROMPTS 選，每個題目是為了引出某一類文法（時態、複數……）。
  作答面向（練）：作答判讀關卡 judge_input()：不是英文句子、太短、太長，都不計分，請學習者重寫。
  回饋面向（評）：grammar.detect() 找出錯誤；回饋關卡 guard() 把站不住的回饋拿掉；第一輪只給提示，重寫後才公布寫法。
  再出題（閉環）：next_prompt() 依這一次最嚴重的錯誤類型選下一題；全對就換一個還沒練過的類型。
"""
import re
from . import grammar

PROMPTS = [
    {"id": "W-tense-1", "focus": "tense", "text": "What did you do last weekend? Write two sentences."},
    {"id": "W-tense-2", "focus": "tense", "text": "Tell me about a trip you took last year. Write two sentences."},
    {"id": "W-agreement-1", "focus": "agreement", "text": "Describe what your best friend does every day. Write two sentences."},
    {"id": "W-agreement-2", "focus": "agreement", "text": "What does your mother or father do on weekends? Write two sentences."},
    {"id": "W-plural-1", "focus": "plural", "text": "What is in your school bag? Say how many of each thing."},
    {"id": "W-plural-2", "focus": "plural", "text": "How many people are in your family, and how many pets do you have?"},
    {"id": "W-verb_form-1", "focus": "verb_form", "text": "What do you want to do this summer? What did you forget to do today?"},
    {"id": "W-verb_form-2", "focus": "verb_form", "text": "What are you good at? What are you interested in?"},
    {"id": "W-article-1", "focus": "article", "text": "What did you eat for breakfast today? Write two sentences."},
    {"id": "W-preposition-1", "focus": "preposition", "text": "When and where do you usually exercise? Write two sentences."},
    {"id": "W-word_order-1", "focus": "word_order", "text": "You are at a bus stop. Ask two questions about the next bus."},
    {"id": "W-word_choice-1", "focus": "word_choice", "text": "How did you feel after your last exam, and why? Write two sentences."},
]
FOCUS_ZH = {"tense": "時態", "agreement": "主詞動詞一致", "plural": "單複數", "verb_form": "動詞形式", "article": "冠詞",
            "preposition": "介系詞", "word_order": "問句字序", "word_choice": "用字與詞性", "comparative": "比較級",
            "pronoun": "代名詞", "countable": "可數與不可數", "sentence_structure": "句子結構"}
ORDER = ["tense", "agreement", "plural", "verb_form", "article", "preposition", "word_order", "word_choice"]


def judge_input(text):
    """作答判讀關卡：回傳 (可以計分嗎, 給學習者的訊息)。擋下的輸入不計分，也不會被當成『答錯』去回饋。"""
    t = text.strip()
    if not t:
        return False, "還沒有輸入內容，請用英文寫一兩句。"
    words = re.findall(r"[A-Za-z']+", t)
    if re.search(r"[一-鿿぀-ヿ]", t) and len(words) < 3:
        return False, "這一題要用英文作答，請用英文重寫。"
    if len(words) < 3:
        return False, "太短了，至少寫一個完整的句子（3 個字以上）。"
    if len(words) > 80:
        return False, "太長了，請寫 80 個字以內，一次練一兩句就好。"
    if len(re.findall(r"[A-Za-z]", t)) < 0.6 * len(re.sub(r"\s", "", t)):
        return False, "看起來不是英文句子，請用英文重寫。"
    return True, ""


def guard(text, findings):
    """回饋關卡：只留下站得住的回饋。
    (1) 指出的片段必須真的在原句裡；(2) 照建議改完之後，同一處不可以再被指出錯（否則是規則自己打架）。"""
    kept, dropped = [], []
    for f in findings:
        if f["span"] not in text:
            dropped.append(dict(f, why="片段不在原句裡")); continue
        fixed = text.replace(f["span"], f["correction"], 1)
        again = [g for g in grammar.detect(fixed) if g["span"] in f["correction"] or f["correction"] in g["span"]]
        if again:
            dropped.append(dict(f, why="照建議改完之後仍被指出錯")); continue
        kept.append(f)
    return kept, dropped


def build_feedback(text, findings, reveal=False):
    """第一輪只說錯在哪一類、在哪個片段，不給寫法；reveal=True（重寫之後）才公布建議寫法。"""
    if not findings:
        return {"text": "這幾句沒有發現規則認得的錯誤。（規則只認得一部分錯誤類型，沒發現不代表完全正確。）", "items": []}
    items = []
    for f in findings:
        line = f"「{f['span']}」：{f['hint']}"
        if reveal:
            line += f" 建議寫法：{f['correction']}"
        items.append({"span": f["span"], "type": FOCUS_ZH.get(f["type"], f["type"]), "line": line})
    head = "下面是建議寫法，對照看看：" if reveal else f"發現 {len(findings)} 處可以改進。先不給答案，請依提示重寫一次："
    return {"text": head + " " + " ".join(i["line"] for i in items), "items": items, "head": head}


def new_state():
    return {"seen": [], "stats": {}, "history": [], "attempt": 0}


def next_prompt(state, findings=None, last=None):
    """再出題：回傳 (題目, 為什麼是這一題)。"""
    def pick(focus):
        pool = [p for p in PROMPTS if p["focus"] == focus]
        fresh = [p for p in pool if p["id"] not in state["seen"]]
        return (fresh or pool or PROMPTS)[0]

    if last is None:
        return pick(ORDER[0]), "第一題：從時態開始。"
    if findings:
        counts = {}
        for f in findings:
            counts[f["type"]] = counts.get(f["type"], 0) + 1
        worst = max(counts, key=lambda k: (counts[k], -ORDER.index(k) if k in ORDER else -99))
        focus = worst if any(p["focus"] == worst for p in PROMPTS) else last["focus"]
        return pick(focus), f"上一題在「{FOCUS_ZH.get(worst, worst)}」出了 {counts[worst]} 個錯，所以下一題再練{FOCUS_ZH.get(focus, focus)}。"
    done = {p["focus"] for p in PROMPTS if p["id"] in state["seen"]}
    rest = [f for f in ORDER if f not in done]
    if rest:
        return pick(rest[0]), f"上一題沒有發現錯誤，換到還沒練過的「{FOCUS_ZH[rest[0]]}」。"
    weakest = max(ORDER, key=lambda f: state["stats"].get(f, 0))
    return pick(weakest), f"各類都練過了，回到目前錯最多的「{FOCUS_ZH[weakest]}」。"


class WritingSession:
    def __init__(self):
        self.state = new_state()
        self.current, self.why = next_prompt(self.state)
        self.state["seen"].append(self.current["id"])
        self.pending = None          # 第一輪發現的錯誤，等學習者重寫

    def question(self):
        return {"id": self.current["id"], "focus": FOCUS_ZH[self.current["focus"]], "prompt": self.current["text"],
                "why": self.why, "round": len(self.state["history"]) + 1, "stage": "重寫" if self.pending else "作答"}

    def answer(self, text):
        ok, msg = judge_input(text)
        if not ok:
            return {"accepted": False, "message": msg, "gate": "作答判讀關卡：這次輸入不計分"}
        raw = grammar.detect(text)
        kept, dropped = guard(text, raw)
        if self.pending is None and kept:                      # 第一輪：只給提示，請學習者重寫
            self.pending = kept
            fb = build_feedback(text, kept)
            return {"accepted": True, "stage": "提示", "feedback": fb, "dropped": len(dropped), "question": self.question()}
        first = self.pending or []                             # 第二輪（或第一輪就沒錯）：結算並出下一題
        fb = build_feedback(text, kept, reveal=True)
        for f in first:
            self.state["stats"][f["type"]] = self.state["stats"].get(f["type"], 0) + 1
        fixed = len(first) - len([f for f in kept if any(f["type"] == g["type"] for g in first)]) if first else 0
        last = self.current
        nxt, why = next_prompt(self.state, first, last)
        self.state["history"].append({"round": len(self.state["history"]) + 1, "id": last["id"], "focus": FOCUS_ZH[last["focus"]],
                                      "first_errors": len(first), "types": "、".join(sorted({FOCUS_ZH.get(f["type"], f["type"]) for f in first})) or "—",
                                      "after_rewrite": len(kept), "next_id": nxt["id"], "next_why": why})
        self.current, self.why, self.pending = nxt, why, None
        self.state["seen"].append(nxt["id"])
        return {"accepted": True, "stage": "結算", "feedback": fb, "fixed": max(fixed, 0), "first_errors": len(first),
                "dropped": len(dropped), "next": self.question(), "history": self.state["history"]}
