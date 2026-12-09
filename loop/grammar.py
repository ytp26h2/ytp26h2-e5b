"""句子檢查：用規則找出學習者句子裡的文法錯誤。這是「評」（回饋面向）的核心，也是回饋關卡實測的對象。

只用規則，不呼叫任何模型，所以它抓得到的只有寫進規則的那些型態；抓不到的照實顯示在「實測」頁。
每一筆發現：{"span": 原句裡有問題的片段, "correction": 建議寫法, "type": 類型, "rule": 規則代號, "hint": 給學習者的提示（不含答案）}

規則是看著「調整用」樣本（資料包 P 部分）寫的；「報數字用」樣本（X 部分）只拿來實測。
"""
import re

VERBS = """go come eat drink play work live like want need help make take bring buy cook feed run jump teach explain tell
speak say study start return save sit wear stay visit ride forget wait finish use get feel see watch listen read write walk
clean pay cost include arrive treat manage solve turn offer carry benefit laugh improve know give show sell learn practice
travel order understand worry create compare click drive look ask keep move pack meet choose join collect call try open
close send leave grow sing think love enjoy hope plan decide spend focus design become fall begin catch find lose win sleep
hurt put major graduate fill complain attract earn remember prefer rent borrow renew drop""".split()
PAST = dict(x.split(":") for x in """go:went come:came eat:ate drink:drank make:made take:took bring:brought buy:bought
feed:fed run:ran teach:taught tell:told speak:spoke say:said sit:sat wear:wore ride:rode forget:forgot get:got feel:felt
see:saw read:read write:wrote pay:paid know:knew give:gave sell:sold understand:understood drive:drove keep:kept meet:met
choose:chose send:sent leave:left grow:grew sing:sang think:thought spend:spent become:became fall:fell begin:began
catch:caught find:found lose:lost win:won sleep:slept hurt:hurt cost:cost put:put have:had do:did is:was are:were am:was""".split())
PP = dict(x.split(":") for x in """go:gone come:come eat:eaten drink:drunk take:taken write:written give:given see:seen
know:known speak:spoken choose:chosen drive:driven ride:ridden forget:forgotten grow:grown become:become begin:begun
fall:fallen wear:worn sing:sung run:run do:done""".split())
WRONG_FORM = dict(x.split(":") for x in """sended:sent teached:taught buyed:bought goed:went eated:ate writed:wrote
drived:drove runned:ran taked:took maked:made catched:caught bringed:brought thinked:thought feeled:felt sleeped:slept
telled:told payed:paid choosed:chose growed:grew knowed:knew speaked:spoke drinked:drank gived:gave selled:sold
leaved:left meeted:met keeped:kept spended:spent finded:found losed:lost falled:fell weared:wore rided:rode
shelfs:shelves sandwichs:sandwiches childs:children mans:men womans:women foots:feet tooths:teeth knifes:knives
lifes:lives leafs:leaves themself:themselves""".split())
UNCOUNT = "homework information advice furniture traffic schoolwork equipment luggage knowledge music trash".split()
NOUNS = """dog cat egg coffee night time hour minute day week month year lesson book bottle bag student friend country
word photo drill ticket apple teammate classroom market problem question advantage price buyer person teacher
teenager member box tree car bus class game song picture shoe sock toy city room test step mistake story""".split()
ADJ_ADV = {"careful": "carefully", "slow": "slowly", "polite": "politely", "responsible": "responsibly", "quick": "quickly",
           "clear": "clearly", "quiet": "quietly", "good": "well", "easy": "easily", "bad": "badly", "usually": "usual"}
COMP = {"big": "bigger", "tall": "taller", "small": "smaller", "cheap": "cheaper", "easy": "easier", "fast": "faster",
        "cool": "cooler", "old": "older", "young": "younger", "happy": "happier", "great": "greater", "good": "better",
        "bad": "worse", "hot": "hotter", "cold": "colder", "long": "longer", "short": "shorter", "high": "higher"}
ED_ING = "tiring boring exciting interesting disappointing embarrassing surprising confusing frightening".split()
ADJS = "cold hot expensive big small tired difficult easy late early long short high busy noisy crowded".split()
PAST_MARK = r"\b(yesterday|last (?:night|week|month|year|summer|winter|time|semester|weekend|friday)|ago|when i was|the next day)\b"
AUX = "do does did don't doesn't didn't can could will would should must might may to not let lets make makes help helps helped and or".split()
V = "(" + "|".join(sorted(VERBS, key=len, reverse=True)) + ")"
SUBJ3 = r"(?:he|she|it|my (?:mother|father|brother|sister|friend|teacher|coach|cousin|grandfather|grandmother|uncle|aunt|dad|mom)|the (?:teacher|waiter|town|store|rent|market|school|doctor|coach))"
ADV = r"(?:always |never |often |usually |sometimes |also |now |still |already |finally )?"
NOT_PLURAL = "this his is was has class bus always sometimes its us yes does glass news thanks perhaps besides was plus across".split()

HINT = {
    "article": "看一下這個名詞前面的冠詞（a／an／the，或不需要冠詞）。",
    "plural": "數一數：這個名詞應該是單數還是複數？",
    "countable": "這個名詞可數嗎？不可數名詞不加 s，也不用 a／an。",
    "agreement": "主詞和動詞的單複數要一致，再讀一次主詞是誰。",
    "tense": "注意事情發生的時間，動詞的時態要跟著改。",
    "verb_form": "這個動詞的形式不對：想想前面那個字後面應該接原形、to V 還是 V-ing。",
    "word_order": "問句（或句子裡的問句）字的順序要調整。",
    "preposition": "介系詞用得不對，或多了、少了一個介系詞。",
    "word_choice": "這裡的用字或詞性不對：想想這個位置需要形容詞、副詞，還是另一個字。",
    "comparative": "比較級的寫法不對。",
    "pronoun": "代名詞的格不對：這個位置是主詞還是受詞？",
    "sentence_structure": "這個句子的連接詞重複了。",
}


def third(v):
    if v in ("have", "do", "go"):
        return {"have": "has", "do": "does", "go": "goes"}[v]
    if re.search(r"(s|x|ch|sh|o)$", v):
        return v + "es"
    if re.search(r"[^aeiou]y$", v):
        return v[:-1] + "ies"
    return v + "s"


def past(v):
    if v in PAST:
        return PAST[v]
    if v.endswith("e"):
        return v + "d"
    if re.search(r"[^aeiou]y$", v):
        return v[:-1] + "ied"
    if v in ("stop", "plan", "drop", "jog"):
        return v + v[-1] + "ed"
    return v + "ed"


def participle(v):
    return PP.get(v, past(v))


def gerund(v):
    if v.endswith("ie"):
        return v[:-2] + "ying"
    if v.endswith("e") and not v.endswith("ee"):
        return v[:-1] + "ing"
    if v in ("run", "sit", "get", "put", "shop", "plan", "stop", "jog", "win", "begin", "forget", "drop"):
        return v + v[-1] + "ing"
    return v + "ing"


def plural(n):
    if re.search(r"(s|x|ch|sh)$", n):
        return n + "es"
    if re.search(r"[^aeiou]y$", n):
        return n[:-1] + "ies"
    return n + "s"


def base_of(w):
    """把變化形還原成原形；不是認得的動詞變化就回傳 None。"""
    w = w.lower()
    for v in VERBS:
        if w != v and w in (third(v), past(v), gerund(v), participle(v)):
            return v
    return None


def keep_case(src, dst):
    return dst[:1].upper() + dst[1:] if src[:1].isupper() else dst


def _clauses(text):
    """粗略切成子句：時間副詞和動詞要在同一個子句裡才算。"""
    out, pos = [], 0
    for m in re.finditer(r"[.!?;,]|\b(?:and|but|so|because|that)\b", text):
        out.append((pos, text[pos:m.start()])); pos = m.end()
    out.append((pos, text[pos:]))
    return out


def detect(text):
    found = []

    def add(span, corr, typ, rule):
        if span and span != corr and text.count(span) >= 1 and not any(f["span"] == span for f in found):
            found.append({"span": span, "correction": corr, "type": typ, "rule": rule, "hint": HINT[typ]})

    I = re.I
    # R1 冠詞 a／an
    for m in re.finditer(r"\b(a|an)\s+([A-Za-z']+)", text):
        art, w = m.group(1), m.group(2).lower()
        vowel = (w[0] in "aeiou" and not re.match(r"(uni|use|usu|one|eu|user)", w)) or re.match(r"(hour|honest)", w)
        if w in UNCOUNT:
            add(m.group(0), m.group(2), "article", "R1")
        elif art.lower() == "a" and vowel:
            add(m.group(0), keep_case(art, "an") + " " + m.group(2), "article", "R1")
        elif art.lower() == "an" and not vowel:
            add(m.group(0), keep_case(art, "a") + " " + m.group(2), "article", "R1")
    # R2 寫錯的不規則變化、不可數名詞加 s
    for m in re.finditer(r"\b[A-Za-z]+\b", text):
        w = m.group(0).lower()
        if w in WRONG_FORM:
            typ = "plural" if WRONG_FORM[w].endswith(("s", "en", "eet", "eeth")) and w != "themself" else "verb_form"
            add(m.group(0), WRONG_FORM[w], "pronoun" if w == "themself" else typ, "R2")
        elif w.endswith("s") and w[:-1] in UNCOUNT:
            add(m.group(0), w[:-1], "countable", "R2")
    # R3 數量詞＋單數名詞；each／every＋複數名詞
    Q = r"(two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|many|several|a few|these|those|both|other|\d+)"
    for m in re.finditer(r"\b" + Q + r"\s+(?:(?:simple|new|big|small|old|different|difficult)\s+)?([a-z]+)\b", text, I):
        n = m.group(2).lower()
        if n in NOUNS and not (m.group(1).lower() == "other" and not re.search(r"\b(from|many|some|with)\s+other\b", text, I)):
            add(m.group(0), m.group(0)[:m.start(2) - m.start()] + plural(n), "plural", "R3")
    for m in re.finditer(r"\bone of (?:the|my|our|his|her|their)\s+(?:\w+est\s+)?(?:night\s+)?([a-z]+)\b", text, I):
        if m.group(1).lower() in NOUNS:
            add(m.group(0), m.group(0)[:m.start(1) - m.start()] + plural(m.group(1)), "plural", "R3")
    for m in re.finditer(r"\b(each|every)\s+([a-z]+)s\b", text, I):
        if m.group(2).lower() in NOUNS:
            add(m.group(0), f"{m.group(1)} {m.group(2)}", "plural", "R3")
    for m in re.finditer(r"\b(\w+)-(day|year|week|hour|minute|month)s\b", text):
        add(m.group(0), f"{m.group(1)}-{m.group(2)}", "plural", "R3")
    # R4 主詞動詞一致
    past_ctx = {pos for pos, c in _clauses(text) if re.search(PAST_MARK, c, I)}

    def in_past(idx):
        return any(pos <= idx < pos + len(c) for pos, c in _clauses(text) if pos in past_ctx)

    for m in re.finditer(r"\b(" + SUBJ3 + r")\s+(" + ADV.strip("()?:") + r")?" + V + r"\b(?!')", text, I):
        before = text[:m.start()].split()
        if before and before[-1].lower().strip(",") in AUX + ["helped", "see", "watch", "saw", "if", "ask", "asked", "tell"]:
            continue
        v = m.group(3).lower()
        if in_past(m.start()) or re.search(r"\b(was|were)\b", text[:m.start()][-40:]):
            add(m.group(0), m.group(0)[:m.start(3) - m.start()] + past(v), "tense", "R5")
        else:
            add(m.group(0), m.group(0)[:m.start(3) - m.start()] + third(v), "agreement", "R4a")
    for m in re.finditer(r"\b(parents|people|friends|classes|students|teammates|children|weekends|tourists|teenagers|we|they)\s+(is|was|has|does)\b", text, I):
        fix = {"is": "are", "was": "were", "has": "have", "does": "do"}[m.group(2).lower()]
        add(m.group(0), f"{m.group(1)} {fix}", "agreement", "R4b")
    for m in re.finditer(r"\b(we|they|you|i|people|children|fishermen|men|women|[a-z]{3,}s)\s+" + ADV + r"([a-z]+)\b", text, I):
        subj, w = m.group(1).lower(), m.group(2).lower()
        b = base_of(w)
        if subj in NOT_PLURAL or not b or w != third(b) or w == b or subj.endswith("ss"):
            continue
        if subj.endswith("s") and subj[:-1] not in NOUNS + ["parent", "weekend", "tourist", "grade", "uniform", "video", "street", "package", "worker", "visitor"]:
            continue
        add(m.group(0), m.group(0)[:m.start(2) - m.start()] + b, "agreement", "R4c")
    for m in re.finditer(r"\b(every \w+|each \w+|everyone|everybody|nobody)\s+(have|do|are|were|" + V[1:-1] + r")\b", text, I):
        v = m.group(2).lower()
        fix = {"have": "has", "do": "does", "are": "is", "were": "was"}.get(v) or (past(v) if in_past(m.start()) else third(v))
        add(m.group(0), f"{m.group(1)} {fix}", "tense" if in_past(m.start()) and v not in ("have", "do") else "agreement", "R4d")
    for m in re.finditer(r"\bthere is (also )?([a-z]+s)\b", text, I):
        if m.group(2).lower() not in NOT_PLURAL:
            add(m.group(0), m.group(0).replace(" is ", " are ", 1), "agreement", "R4e")
    for m in re.finditer(r"\bHere are the ([a-z]+)\b", text):
        if not m.group(1).endswith("s"):
            add(m.group(0), f"Here is the {m.group(1)}", "agreement", "R4e")
    # R6 助動詞、情態動詞後面要用原形
    for m in re.finditer(r"\b(does|do|did|doesn't|don't|didn't)\s+(not\s+)?((?:it|he|she|they|you|we|I|the \w+)\s+)?([a-z]+)\b", text, I):
        b = base_of(m.group(4))
        if b and m.group(4).lower() != gerund(b):
            add(m.group(0), m.group(0)[:m.start(4) - m.start()] + b, "verb_form", "R6a")
    for m in re.finditer(r"\b(can|could|will|would|should|must|might|may|can't|cannot|won't)\s+(not\s+)?(always\s+|also\s+)?([a-z]+)\b", text, I):
        b = base_of(m.group(4))
        if b:
            add(m.group(0), m.group(0)[:m.start(4) - m.start()] + b, "verb_form", "R6b")
        elif m.group(4).lower() in "responsible happy ready late able careful proud afraid glad sorry free busy".split():
            add(m.group(0), m.group(0)[:m.start(4) - m.start()] + "be " + m.group(4), "verb_form", "R6b")
    for m in re.finditer(r"\b(used|required|ready|able|want|wants|wanted|need|going|decided|hope|plan|have|has|had) to ([a-z]+)\b", text, I):
        b = base_of(m.group(2))
        if b and not (m.group(1).lower() == "used" and re.search(r"\b(am|is|are|was|were|get|got)\s+used to " + m.group(2), text, I)):
            add(m.group(0), f"{m.group(1)} to {b}", "verb_form", "R6c")
    for m in re.finditer(r"\blooking forward to " + V + r"\b", text, I):
        add(m.group(0), "looking forward to " + gerund(m.group(1).lower()), "verb_form", "R6c")
    # R7 動詞後面少了 to；介系詞後面要用 V-ing
    for m in re.finditer(r"\b(want|wants|wanted|forgot|forget|need|needs|hope|hopes|decided|like|likes|began|learn how|how|asked (?:us|me|him|her|them)|allow \w+)\s+" + V + r"\b", text, I):
        head = m.group(1).lower()
        if head == "how" and re.search(r"\bhow\s+(do|does|did|can|much|many|long|often)", m.group(0), I):
            continue
        if head in ("like", "likes", "need", "needs", "want", "wants") and m.group(2).lower() in ("work", "help", "look", "play", "study", "love", "hope", "plan", "order", "design", "focus", "drop", "turn", "start", "return"):
            if head in ("need", "needs") or m.group(2).lower() not in ("play",):
                continue
        add(m.group(0), f"{m.group(1)} to {m.group(2)}", "verb_form", "R7a")
    for m in re.finditer(r"\b(for|by|without|instead of|interested in|good at)\s+" + V + r"\b", text, I):
        prep, v = m.group(1), m.group(2).lower()
        if v in "work help play study love hope plan order design focus drop turn start return look call walk run sleep drink use cost travel practice rent".split() and prep.lower() in ("for", "by"):
            if not re.match(r"\s+(off|on|up|down|the|a|my|our|his|her|their|your|some|new|[a-z]+er\b)", text[m.end():], I) or v in ("work", "help", "play", "love", "sleep", "use", "travel", "practice", "rent", "study"):
                continue
        if prep.lower() == "for":
            add(m.group(0), keep_case(prep, "to") + " " + v, "verb_form", "R7b")
        else:
            add(m.group(0), f"{prep} {gerund(v)}", "verb_form", "R7b")
    # R8 完成式要用過去分詞；被動要用過去分詞
    for m in re.finditer(r"\b(have|has|had|haven't|hasn't|hadn't)\s+(not\s+|already\s+|just\s+|never\s+)?([a-z]+)\b", text, I):
        w = m.group(3).lower()
        if w in ("start", "finish", "bring", "shape", "eat", "go", "see", "do", "become", "take", "write", "decide", "visit", "learn", "work", "live", "wait") and not re.match(r"\s+(to|a|an|the|my|some)\b", text[m.end() - len(w) - 1:m.end()]):
            add(m.group(0), m.group(0)[:m.start(3) - m.start()] + participle(w), "verb_form", "R8")
        elif w in PAST.values() and w not in PP.values() and any(PAST[k] == w and k in PP and PP[k] != w for k in PAST):
            k = next(k for k in PAST if PAST[k] == w and k in PP)
            add(m.group(0), m.group(0)[:m.start(3) - m.start()] + PP[k], "verb_form", "R8")
    for m in re.finditer(r"\b(am|is|are|was|were|been)\s+(chose|took|wrote|gave|ate|spoke|drove|forgot|saw|wore|rode|grew|knew)\b", text, I):
        k = next(k for k in PAST if PAST[k] == m.group(2).lower())
        add(m.group(0), f"{m.group(1)} {PP[k]}", "verb_form", "R8")
    for m in re.finditer(r"\b(help|helps|helped)\s+(me|him|her|us|them|my \w+)\s+([a-z]+ing)\b", text, I):
        b = base_of(m.group(3))
        if b:
            add(m.group(0), f"{m.group(1)} {m.group(2)} {b}", "verb_form", "R8")
    for m in re.finditer(r"\b(make|makes|made)\s+(me|him|her|us|them)\s+to\s+([a-z]+)\b", text, I):
        add(m.group(0), f"{m.group(1)} {m.group(2)} {m.group(3)}", "verb_form", "R8")
    for m in re.finditer(r"\bI am (enjoy|like|want|need|know|understand|agree)\b", text):
        add(m.group(0), "I " + m.group(1), "verb_form", "R8")
    for m in re.finditer(r"\bI am (understanding|knowing|wanting|liking|needing|believing|agreeing)\b", text):
        add(m.group(0), "I " + base_of(m.group(1)) if base_of(m.group(1)) else "I " + m.group(1)[:-3], "verb_form", "R8")
    for m in re.finditer(r"\b(Is|Are|is|are|was|were)\s+(\w+)\s+(include|close|open|cancel)\s+(in|by|on|at)\b", text):
        add(f"{m.group(2)} {m.group(3)}", f"{m.group(2)} {past(m.group(3))}", "verb_form", "R8")
    # R5 時態：同一個子句裡有過去時間，動詞卻是現在式
    for pos, c in _clauses(text):
        if pos not in past_ctx:
            continue
        for m in re.finditer(r"\b(I|we|he|she|it|they|you|my \w+|the \w+)\s+" + ADV + r"(is|are|am|" + V[1:-1] + r")\b(?!')", c, I):
            v = m.group(2).lower()
            pre = c[:m.start()].split()
            if pre and pre[-1].lower() in AUX:
                continue
            fix = "were" if v == "are" else past(v)
            add(m.group(0), m.group(0)[:m.start(2) - m.start()] + fix, "tense", "R5")
        m = re.search(r"\b(I|we|they|you) have (\w+ed|" + "|".join(set(PP.values())) + r")\b", c, I)
        if m and re.search(r"\bago\b|\blast\b|yesterday", c, I):
            k = next((k for k in PP if PP[k] == m.group(2).lower()), None)
            add(m.group(0), f"{m.group(1)} {past(k) if k else m.group(2)}", "tense", "R5")
    for m in re.finditer(r"\b(I|We|They) have (a|an) (\w+) since\b", text):
        add(m.group(0), f"{m.group(1)} have had {m.group(2)} {m.group(3)} since", "tense", "R5")
    for m in re.finditer(r"\b(I am|We are|They are|He is|She is) (\w+ing) for (almost |about |over )?(\w+) (minutes|hours|days|weeks|months|years)\b", text):
        be = "has" if m.group(1).split()[1] == "is" else "have"
        add(f"{m.group(1)} {m.group(2)} for", f"{m.group(1).split()[0]} {be} been {m.group(2)} for", "tense", "R5")
    for m in re.finditer(r"\b(I|We|They) already " + V + r"\b", text):
        add(m.group(0), f"{m.group(1)} have already {participle(m.group(2).lower())}", "tense", "R5")
    # R9 問句的字序
    WH = r"(What time|How much money|How much|How long|How many \w+|How often|When|Where|What|Why|How)"
    for m in re.finditer(r"\b" + WH + r"\s+(I|you|he|she|it|we|they|the \w+)\s+(will|can|should|is|are|was|were|would|could)\b([^?.!]*)\?", text):
        add(f"{m.group(1)} {m.group(2)} {m.group(3)}", f"{m.group(1)} {m.group(3)} {m.group(2)}", "word_order", "R9")
    for m in re.finditer(r"\b" + WH + r"\s+(it|he|she)\s+([a-z]+)s\?", text):
        if base_of(m.group(3) + "s"):
            add(f"{m.group(1)} {m.group(2)} {m.group(3)}s", f"{m.group(1)} does {m.group(2)} {m.group(3)}", "word_order", "R9")
    for m in re.finditer(r"\b" + WH + r"\s+(the \w+|it)\s+(is|are)\?", text):
        add(f"{m.group(1)} {m.group(2)} {m.group(3)}", f"{m.group(1)} {m.group(3)} {m.group(2)}", "word_order", "R9")
    for m in re.finditer(r"\b(tell me|know|wonder|asked|ask)\s+(where|what|when|how|why)\s+(is|are|was|were|had|can|will|should)\s+(I|you|he|she|it|we|they|(?:the|my)(?: \w+){1,2}?)(?=\s+(?:for|in|on|at|to|of)\b|[.?!,]|$)", text, I):
        add(f"{m.group(2)} {m.group(3)} {m.group(4)}", f"{m.group(2)} {m.group(4)} {m.group(3)}", "word_order", "R9")
    # R10 固定的搭配與常見錯誤
    FIX = [
        (r"\bmore better\b", "better", "word_choice"),
        (r"\b(?:the )?more (\w+er)\b", r"\1", "word_choice"),
        (r"\btoo much (" + "|".join(ADJS) + r")\b", r"too \1", "word_choice"),
        (r"\btoo much (hours|people|students|books|cars|things)\b", r"too many \1", "word_choice"),
        (r"\btoo many (plastic|water|money|time|homework|traffic|trash|paper)\b", r"too much \1", "word_choice"),
        (r"\b(listen|listening|listened) (music|the|him|her|me)\b", r"\1 to \2", "preposition"),
        (r"\b(waiting|wait|waited) (the|him|her|you|me)\b", r"\1 for \2", "preposition"),
        (r"\bon online\b", "online", "preposition"),
        (r"\bin (this|next|last|every) (\w+)\b", r"\1 \2", "preposition"),
        (r"\bon every (\w+)\b", r"every \1", "preposition"),
        (r"\bin (\w+) o'clock\b", r"at \1 o'clock", "preposition"),
        (r"\bo'clock in the night\b", "o'clock at night", "word_choice"),
        (r"\bin night\b", "at night", "preposition"),
        (r"\bafraid with\b", "afraid of", "preposition"),
        (r"\bdifferent with\b", "different from", "preposition"),
        (r"\bproud for\b", "proud of", "preposition"),
        (r"\bpay attention on\b", "pay attention in", "preposition"),
        (r"\bcomplain the\b", "complain about the", "preposition"),
        (r"\bbusy for\b", "busy with", "preposition"),
        (r"\bgo to (hiking|shopping|swimming|jogging|camping)\b", r"go \1", "preposition"),
        (r"\bduring (two|three|four|five|many|several|\d+) (years|months|weeks|days|hours)\b", r"for \1 \2", "preposition"),
        (r"\b(\w+ times?) in a (week|day|month|year)\b", r"\1 a \2", "preposition"),
        (r"\bby the (credit card|bus|train|car)\b", r"by \1", "article"),
        (r"\bthe (Hokkaido|Japan|Taiwan|Taipei|Kyoto|Tokyo|Osaka)\b", r"\1", "article"),
        (r"\b(about|of|through) the (space|nature|security)\b", r"\1 \2", "article"),
        (r"\bin (bad|good) mood\b", r"in a \1 mood", "article"),
        (r"\bonly few\b", "only a few", "article"),
        (r"\b(buy|bought|get|got|need|want) (new|big|small|good) one\b", r"\1 a \2 one", "article"),
        (r"\bsome times to\b", "some time to", "countable"),
        (r"\b(lose|losing|lost|keep|keeping|has|had|in|of|with|for) it's\b", r"\1 its", "word_choice"),
        (r"\bas ([\w ]{3,30}?) than\b", r"as \1 as", "word_choice"),
        (r"\bthan usually\b", "than usual", "word_choice"),
        (r"\bsuggested me to (\w+)\b", r"suggested that I \1", "verb_form"),
        (r"\b(bring|give|tell|show|help|ask|call|with) (she|he|they)\b(?! (?:is|was|are|were|will|can|has|have)\b)", None, "pronoun"),
        (r"\b(brought|helped|told|gave|asked|invited|with|between) (my|our|the) (\w+) and I\b", r"\1 \2 \3 and me", "pronoun"),
        (r"(?:^|(?<=[.,;] ))(my|our|the) (\w+) and me (?=\w)", None, "pronoun"),
        (r"\b(Although [^.,]*), but\b", r"\1,", "sentence_structure"),
    ]
    OBJ = {"she": "her", "he": "him", "they": "them"}
    for pat, rep, typ in FIX:
        for m in re.finditer(pat, text, I):
            if rep is None and typ == "pronoun" and m.lastindex == 2 and m.group(2).lower() in OBJ:
                add(m.group(0), f"{m.group(1)} {OBJ[m.group(2).lower()]}", typ, "R10")
            elif rep is None:
                add(m.group(0).strip(), f"{m.group(1)} {m.group(2)} and I", typ, "R10")
            else:
                add(m.group(0), keep_case(m.group(0), m.expand(rep)), typ, "R10")
    for m in re.finditer(r"\bmore (" + "|".join(COMP) + r")\b", text, I):
        add(m.group(0), COMP[m.group(1).lower()], "comparative", "R10")
    for m in re.finditer(r"\b(I|We|He|She|They)\s+(am|is|are|was|were|feel|felt)\s+(so |very |really |too )?(" + "|".join(ED_ING) + r")\b", text):
        add(m.group(0), m.group(0)[:-3] + "ed", "word_choice", "R10")
    for m in re.finditer(r"\b(am|is|are|was|were)\s+(very |so |really )?(kindly|carefully|quickly|slowly|politely)\b(?=\s*[.!?]|$)", text):
        adj = {v: k for k, v in ADJ_ADV.items()}.get(m.group(3), m.group(3)[:-2])
        add(f"{m.group(2) or ''}{m.group(3)}", f"{m.group(2) or ''}{adj}", "word_choice", "R10")
    for m in re.finditer(r"\b([a-z]+)\s+(more )?(careful|slow|polite|responsible|quick|clear|quiet|good|easy)\b(?=\s*(?:[.,!?]|and\b|but\b|at night\b|$))", text, I):
        prev = m.group(1).lower()
        if prev in "am is are was were be been very so too as a an the not feel feels felt look looks sound sounds seem seems get gets become stay really quite pretty that this it more".split():
            continue
        add(f"{m.group(1)} {m.group(2) or ''}{m.group(3)}", f"{m.group(1)} {m.group(2) or ''}{ADJ_ADV[m.group(3).lower()]}", "word_choice", "R10")
    for m in re.finditer(r"\b(look|looks|feel|feels|sound|sounds|seem|seems)\s+(similarly|badly|nicely|strangely)\b", text, I):
        add(m.group(0), f"{m.group(1)} {m.group(2)[:-2]}", "word_choice", "R10")
    # 依出現位置排序
    found.sort(key=lambda f: text.find(f["span"]))
    return found


def apply(text, findings):
    for f in findings:
        text = text.replace(f["span"], f["correction"], 1)
    return text


def score(text):
    """作文分數：100 分起算，每個發現扣 6 分。只是一個簡單的單調函數，用來檢查「錯越多分數越低」。"""
    return max(0, 100 - 6 * len(detect(text)))
