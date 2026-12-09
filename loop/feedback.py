"""評：一則回饋。答錯時說明所選選項為什麼不合、給一條線索，不公布答案。"""
from .bank import SKILL_ZH

GENERIC = "這個選項放進句子裡語意不通。再讀一次整句，想想空格需要什麼意思的字。"


def leaks_answer(text, item):
    """回饋關卡：答錯時的回饋不可以出現正解。"""
    return item["answer"].lower() in text.lower()


def evaluate(item, choice):
    correct = choice == item["answer"]
    zh = SKILL_ZH[item["skill"]]
    if correct:
        text = f"答對了。{choice} 是「{item['gloss'][choice]}」的意思。"
        return {"correct": True, "text": text, "guard": "不適用"}
    text = f"「{choice}」是「{item['gloss'][choice]}」的意思，放進這句話語意不通。線索：{item['clue']}（答案先不公布，接下來再練一題{zh}。）"
    guard = "通過"
    if leaks_answer(text, item):
        text, guard = GENERIC, "原回饋含正解，已換成通用提示"
    return {"correct": False, "text": text, "guard": guard}
