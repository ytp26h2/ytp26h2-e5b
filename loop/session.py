"""把出、練、評、再出下一題接成一圈。CLI 和網頁共用。"""
from . import bank as bankmod, feedback, gate, selector
from .bank import SKILL_ZH


class Session:
    def __init__(self, bank=None):
        self.bank = bank if bank is not None else bankmod.build()[0]
        self.state = selector.new_state()
        self.current, self.why = selector.next_item(self.bank, self.state)
        self.state["seen"].append(self.current["id"])

    def question(self):
        it = self.current
        return {"id": it["id"], "skill": SKILL_ZH[it["skill"]], "level": it["level"], "stem": it["stem"],
                "options": bankmod.shuffled_options(it), "why": self.why, "round": len(self.state["history"]) + 1,
                "checks": gate.explain(it)}

    def answer(self, choice):
        """作答判讀關卡：作答必須是這一題的四個選項之一，否則不計分、不前進。"""
        it = self.current
        if choice not in it["options"]:
            return {"accepted": False, "message": "作答判讀關卡：這個輸入不是四個選項之一，不計分。請從四個選項中選一個。"}
        fb = feedback.evaluate(it, choice)
        note = selector.record(self.state, it, fb["correct"])
        nxt, why = selector.next_item(self.bank, self.state, it, fb["correct"], note)
        self.state["history"].append({"round": len(self.state["history"]) + 1, "id": it["id"], "skill": SKILL_ZH[it["skill"]],
                                      "level": it["level"], "choice": choice, "correct": fb["correct"],
                                      "feedback": fb["text"], "next_id": nxt["id"], "next_why": why})
        self.current, self.why = nxt, why
        if nxt["id"] in self.state["seen"]:
            self.state["seen"].remove(nxt["id"])
        self.state["seen"].append(nxt["id"])
        return {"accepted": True, "correct": fb["correct"], "feedback": fb["text"], "feedback_guard": fb["guard"],
                "next": self.question()}
