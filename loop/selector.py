"""再出下一題：由上一題的結果決定。規則固定，不用隨機，也不是固定題序。

  答錯 → 同詞類再練一題（不同題）；同詞類連錯兩次降一級。
  答對 → 若同詞類有先前答錯的題，回頭重試那一題；
         否則換到還沒練過的詞類，都練過就換到答對率最低的詞類；同詞類連對兩次升一級。
"""
from .bank import SKILLS, SKILL_ZH, LEVELS


def new_state():
    return {"level": {s: "A2" for s in SKILLS}, "right_streak": {s: 0 for s in SKILLS},
            "wrong_streak": {s: 0 for s in SKILLS}, "stats": {s: [0, 0] for s in SKILLS},
            "seen": [], "retry": [], "history": []}


def record(state, item, correct):
    s = item["skill"]
    state["stats"][s][1] += 1
    note = ""
    if correct:
        state["stats"][s][0] += 1
        state["right_streak"][s] += 1; state["wrong_streak"][s] = 0
        if item["id"] in state["retry"]:
            state["retry"].remove(item["id"])
        if state["right_streak"][s] >= 2 and state["level"][s] == "A2":
            state["level"][s] = "B1"; state["right_streak"][s] = 0
            note = f"{SKILL_ZH[s]}連對兩次，升到 B1。"
    else:
        state["wrong_streak"][s] += 1; state["right_streak"][s] = 0
        if item["id"] not in state["retry"]:
            state["retry"].append(item["id"])
        if state["wrong_streak"][s] >= 2 and state["level"][s] == "B1":
            state["level"][s] = "A2"; state["wrong_streak"][s] = 0
            note = f"{SKILL_ZH[s]}連錯兩次，降到 A2。"
    return note


def _pick(bank, state, skill, exclude=None):
    """先找同程度沒看過的，再找同詞類沒看過的，最後挑同詞類最久沒出現的。"""
    level = state["level"][skill]
    pool = [it for it in bank if it["skill"] == skill and it["id"] != exclude]
    unseen = [it for it in pool if it["id"] not in state["seen"]]
    same_level = [it for it in unseen if it["level"] == level]
    if same_level:
        return same_level[0]
    if unseen:
        return unseen[0]
    return min(pool, key=lambda it: state["seen"].index(it["id"])) if pool else None


def next_item(bank, state, last=None, last_correct=None, note=""):
    """回傳 (題目, 為什麼是這題)。"""
    by_id = {it["id"]: it for it in bank}
    if last is None:
        item = _pick(bank, state, SKILLS[0])
        return item, "第一題：從動詞 A2 開始。"
    s, zh = last["skill"], SKILL_ZH[last["skill"]]
    if not last_correct:
        item = _pick(bank, state, s, exclude=last["id"])
        return item, f"上一題（{zh}）答錯，所以再練一題{zh}（{state['level'][s]}）。{note}"
    retry = [i for i in state["retry"] if i in by_id and by_id[i]["skill"] == s and i != last["id"]]
    if retry:
        return by_id[retry[0]], f"剛才答對了一題{zh}，回頭重試先前答錯的那一題，確認是不是真的會了。{note}"
    others = [k for k in SKILLS if k != s]
    start = SKILLS.index(s)
    order = sorted(others, key=lambda k: (SKILLS.index(k) - start) % len(SKILLS))   # 從下一個詞類開始輪
    fresh = [k for k in order if state["stats"][k][1] == 0]
    if fresh:
        k = fresh[0]
        why = f"上一題（{zh}）答對，換到還沒練過的{SKILL_ZH[k]}。{note}"
    else:
        rate = lambda k: state["stats"][k][0] / state["stats"][k][1]
        k = min(order, key=rate)
        r, n = state["stats"][k]
        if len({rate(x) for x in SKILLS}) == 1:
            why = f"上一題（{zh}）答對，各詞類答對率相同，輪到{SKILL_ZH[k]}。{note}"
        else:
            why = f"上一題（{zh}）答對，換到目前答對率最低的{SKILL_ZH[k]}（{r}/{n}）。{note}"
    return _pick(bank, state, k), why
