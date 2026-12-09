"""實測：把樣本庫裡的樣本送進三個關卡，算出抓到幾筆、誤判幾筆、漏掉的是哪些。

網頁的「實測」頁（/lab）和 tools/evaluate.py 都呼叫這裡。結果分三欄：
  調整用（P）  ：寫規則時看過的樣本。數字會偏高，只能說明規則「有在動」。
  報數字用（X）：寫規則時不拿來調整的樣本。對外報的是這一欄。
  自建（own）  ：自己寫的 10 筆克漏字樣本，同樣只拿來報數字。
"""
import re
from collections import defaultdict
from . import gate, grammar, store, writing

SRC = [("P", "調整用（資料包 P）"), ("X", "報數字用（資料包 X）"), ("own", "報數字用（自建）")]


def _norm(s):
    return re.sub(r"[^a-z0-9' ]+", " ", s.lower()).split()


def _contains(short, long_):
    n = len(short)
    return any(long_[i:i + n] == short for i in range(len(long_) - n + 1))


def overlap(a, b):
    """和資料包 score.py 相同的片段比對：以字詞為單位。"""
    ta, tb = _norm(a), _norm(b)
    if not ta or not tb:
        return False
    if (_contains(ta, tb) or _contains(tb, ta)) and abs(len(ta) - len(tb)) <= 3:
        return True
    A, B = set(ta), set(tb)
    return len(A & B) / len(A | B) >= 0.5


def _match(gold, pred):
    used, hit = set(), []
    for g in gold:
        for j, p in enumerate(pred):
            if j not in used and overlap(g["span"], p["span"]):
                used.add(j); hit.append((g, p)); break
    return hit, [p for j, p in enumerate(pred) if j not in used]


def cloze(source, llm_fn=None):
    """出題關卡：有問題的題目擋下幾筆、沒問題的題目誤擋幾筆。比較基準是「沒有關卡，全部放行」。"""
    rows = store.rows("cloze", source)
    by_type, misses, false_alarms = defaultdict(lambda: [0, 0]), [], []
    caught = fa = 0
    for r in rows:
        res = gate.check(r["payload"], llm_fn)
        blocked = not res["pass"]
        if r["known"] == "有問題":
            by_type[r["flaw_type"]][1] += 1
            if blocked:
                caught += 1; by_type[r["flaw_type"]][0] += 1
            else:
                misses.append({"id": r["id"], "type": r["flaw_type"], "text": r["payload"]["stem"], "note": r["note"]})
        elif blocked:
            fa += 1
            false_alarms.append({"id": r["id"], "text": r["payload"]["stem"], "note": "；".join(res["reasons"])})
    nf = sum(1 for r in rows if r["known"] == "有問題")
    return {"n": len(rows), "caught": [caught, nf], "false_alarm": [fa, len(rows) - nf], "baseline_caught": [0, nf],
            "by_type": {k: v for k, v in sorted(by_type.items())}, "misses": misses, "false_alarms": false_alarms}


def sentences(source):
    """回饋關卡（句子）：標註的錯抓到幾個；沒有錯的句子被指出錯的有幾句。比較基準是「不檢查」。"""
    rows = store.rows("sentence", source)
    by_type, misses, false_alarms = defaultdict(lambda: [0, 0]), [], []
    caught = n_err = clean_flagged = n_clean = exact = extra = 0
    for r in rows:
        found = grammar.detect(r["text"])
        gold = r["payload"]["errors"]
        if not gold:
            n_clean += 1
            if found:
                clean_flagged += 1
                false_alarms.append({"id": r["id"], "text": r["text"], "note": "；".join(f"{f['span']} → {f['correction']}（{f['rule']}）" for f in found)})
            continue
        hit, rest = _match(gold, found)
        extra += len(rest)
        for g in gold:
            by_type[g["type"]][1] += 1; n_err += 1
        for g, p in hit:
            by_type[g["type"]][0] += 1; caught += 1
            if _norm(p["correction"]) in [_norm(c) for c in [g["correction"]] + g.get("alt_corrections", [])]:
                exact += 1
        for g in gold:
            if not any(g is h[0] for h in hit):
                misses.append({"id": r["id"], "type": g["type"], "text": r["text"], "note": f"{g['span']} → {g['correction']}"})
    return {"n": len(rows), "caught": [caught, n_err], "false_alarm": [clean_flagged, n_clean], "baseline_caught": [0, n_err],
            "exact_correction": [exact, caught], "extra_flags_in_error_sentences": extra,
            "by_type": {k: v for k, v in sorted(by_type.items())}, "misses": misses, "false_alarms": false_alarms}


def essays(source):
    """回饋關卡（作文）：同一篇的不同版本，錯越多分數要越低。比較基準是「每篇都給同分」（排序正確率 0.5）。"""
    rows = store.rows("essay", source)
    groups, caught, n_err, clean_flagged, n_clean = defaultdict(list), 0, 0, 0, 0
    wrong_pairs = []
    for r in rows:
        found = grammar.detect(r["text"])
        p = r["payload"]
        groups[p["base_id"]].append((p["n_errors"], max(0, 100 - 6 * len(found)), r["id"]))
        hit, rest = _match(p["errors"], found)
        caught += len(hit); n_err += len(p["errors"])
        if not p["errors"]:
            n_clean += 1; clean_flagged += 1 if found else 0
    pairs = good = 0.0
    for items in groups.values():
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                (ni, si, a), (nj, sj, b) = items[i], items[j]
                if ni == nj:
                    continue
                pairs += 1
                ok = si > sj if ni < nj else sj > si
                good += 1 if ok else (0.5 if si == sj else 0)
                if not ok:
                    wrong_pairs.append({"id": f"{a} / {b}", "type": "排序", "text": f"{ni} 個錯 → {si} 分；{nj} 個錯 → {sj} 分", "note": "同分" if si == sj else "順序相反"})
    return {"n": len(rows), "order": [good, pairs], "baseline_order": 0.5, "caught": [caught, n_err],
            "false_alarm": [clean_flagged, n_clean], "misses": wrong_pairs, "false_alarms": []}


def feedback_guard(source):
    """回饋關卡的兩項自我檢查，對象是有錯的句子：
    (1) 把系統自己的修正句再送回去檢查，不應該再指出錯；(2) 給學習者的第一輪提示裡不可以出現修正後的寫法。"""
    rows = [r for r in store.rows("sentence", source) if grammar.detect(r["text"])]
    stable = leak = 0
    unstable = []
    for r in rows:
        found = grammar.detect(r["text"])
        fixed = grammar.apply(r["text"], found)
        again = grammar.detect(fixed)
        if not again:
            stable += 1
        else:
            unstable.append({"id": r["id"], "type": "修正句又被指出錯", "text": fixed, "note": "；".join(f"{f['span']} → {f['correction']}" for f in again)})
        fb = writing.build_feedback(r["text"], found)
        if any(f["correction"].lower() in fb["text"].lower() for f in found if f["correction"].lower() not in r["text"].lower()):
            leak += 1
    return {"n": len(rows), "stable": [stable, len(rows)], "hint_leaks_answer": [leak, len(rows)], "misses": unstable}


def run(llm_fn=None):
    if not store.available():
        return {"available": False}
    out = {"available": True, "summary": store.summary(), "sources": SRC,
           "cloze": {}, "sentence": {}, "essay": {}, "guard": {}}
    for s, _ in SRC:
        out["cloze"][s] = cloze(s, llm_fn)
        if s != "own":
            out["sentence"][s] = sentences(s); out["essay"][s] = essays(s); out["guard"][s] = feedback_guard(s)
    return out
