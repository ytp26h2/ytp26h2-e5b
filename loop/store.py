"""樣本庫：把所有「已知有問題／已知沒問題」的樣本放進一個 SQLite 資料庫，並提供相似樣本檢索。

為什麼要有樣本庫：三個關卡（出題關卡、作答判讀關卡、回饋關卡）都靠樣本來調整與實測。樣本散在各個 JSON 檔時，
很難回答「這一筆是哪裡來的、拿來調整還是拿來報數字、同一類有幾筆」。放進資料庫後這些都是一句查詢。

資料來源（tools/build_db.py 匯入）：
  own  ：自建樣本 tests/planted.json（進 repo）
  P    ：進階練習資料包的 P 部分（調整用）
  X    ：進階練習資料包的 X 部分（報數字用）
只用標準函式庫。資料庫檔 data/samples.db 由工具產生，不進 repo。
"""
import json, math, os, re, sqlite3
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "data", "samples.db")
SCHEMA = """
CREATE TABLE IF NOT EXISTS samples(
  id TEXT PRIMARY KEY,      -- 樣本編號，例如 A-X-003、B-P-01#3、T04
  kind TEXT NOT NULL,       -- cloze（克漏字題）／sentence（學習者的一句話）／essay（一篇作文）
  source TEXT NOT NULL,     -- own／P／X
  role TEXT NOT NULL,       -- 調整用／報數字用
  known TEXT NOT NULL,      -- 有問題／沒問題
  flaw_type TEXT,           -- 問題類型（沒問題時為空）
  note TEXT,                -- 中文說明：問題在哪裡
  text TEXT NOT NULL,       -- 檢索用的文字
  payload TEXT NOT NULL     -- 完整內容（JSON）
);
CREATE INDEX IF NOT EXISTS idx_kind ON samples(kind, source, known);
"""


def connect(path=None):
    con = sqlite3.connect(path or DB)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def available():
    return os.path.exists(DB)


def add(con, **s):
    s["payload"] = json.dumps(s["payload"], ensure_ascii=False)
    con.execute("INSERT OR REPLACE INTO samples VALUES(:id,:kind,:source,:role,:known,:flaw_type,:note,:text,:payload)", s)


def rows(kind=None, source=None):
    if not available():
        return []
    con = connect()
    q, args = "SELECT * FROM samples WHERE 1=1", []
    if kind:
        q += " AND kind=?"; args.append(kind)
    if source:
        q += " AND source=?"; args.append(source)
    out = [dict(r, payload=json.loads(r["payload"])) for r in con.execute(q + " ORDER BY source, id", args)]
    con.close()
    return out


def summary():
    if not available():
        return []
    con = connect()
    out = [dict(r) for r in con.execute(
        "SELECT kind, source, role, known, COUNT(*) AS n FROM samples GROUP BY kind, source, role, known ORDER BY kind, source, known")]
    con.close()
    return out


# ---- 相似樣本檢索：TF-IDF 餘弦相似度。這是最小的「檢索」；要換成向量索引（RAG）時，只需要換掉 Index 這個類別 ----
def _tokens(s):
    return re.findall(r"[a-z']+", s.lower())


class Index:
    def __init__(self, items):
        self.items = items
        docs = [Counter(_tokens(it["text"])) for it in items]
        df = Counter(w for d in docs for w in d)
        n = max(len(docs), 1)
        self.idf = {w: math.log((n + 1) / (c + 1)) + 1 for w, c in df.items()}
        self.vecs = [self._vec(d) for d in docs]

    def _vec(self, counts):
        v = {w: c * self.idf.get(w, 1.0) for w, c in counts.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {w: x / norm for w, x in v.items()}

    def search(self, text, k=3, exclude_id=None):
        q = self._vec(Counter(_tokens(text)))
        scored = []
        for it, v in zip(self.items, self.vecs):
            if it["id"] == exclude_id:
                continue
            s = sum(x * v.get(w, 0.0) for w, x in q.items())
            if s > 0:
                scored.append((s, it))
        scored.sort(key=lambda x: -x[0])
        return [dict(it, score=round(s, 3)) for s, it in scored[:k]]


_IDX = {}


def similar(text, kind="cloze", k=3, exclude_id=None, only_role=None):
    """回傳樣本庫裡最像的 k 筆。only_role='調整用' 時只查調整用的樣本：
    拿相似樣本給關卡當參考時，不可以偷看報數字用的樣本。"""
    key = (kind, only_role)
    if key not in _IDX:
        _IDX[key] = Index([r for r in rows(kind) if only_role is None or r["role"] == only_role])
    return _IDX[key].search(text, k, exclude_id)
