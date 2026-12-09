"""LLM 呼叫（選用）。只用標準函式庫；設定讀 .env，不填就視為沒有 LLM。"""
import json, os, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_env(path=None):
    cfg = {}
    path = path or os.path.join(ROOT, ".env")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.split("#", 1)[0].strip()
                if "=" in line:
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY"):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    return cfg


def configured():
    c = load_env()
    return bool(c.get("LLM_PROVIDER") and c.get("LLM_MODEL") and c.get("LLM_API_KEY"))


def describe():
    c = load_env()
    return f"{c.get('LLM_PROVIDER')}/{c.get('LLM_MODEL')}" if configured() else "未設定"


def _post(url, headers, body, timeout=60):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"content-type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def ask(prompt):
    """送一段文字給模型，回傳模型的文字。失敗時丟例外，由呼叫端決定怎麼處理。"""
    c = load_env()
    prov, model, key = c["LLM_PROVIDER"].lower(), c["LLM_MODEL"], c["LLM_API_KEY"]
    if prov == "anthropic":
        d = _post("https://api.anthropic.com/v1/messages",
                  {"x-api-key": key, "anthropic-version": "2023-06-01"},
                  {"model": model, "max_tokens": 300, "temperature": 0,
                   "messages": [{"role": "user", "content": prompt}]})
        return "".join(b.get("text", "") for b in d["content"])
    if prov == "openai":
        d = _post("https://api.openai.com/v1/chat/completions",
                  {"authorization": f"Bearer {key}"},
                  {"model": model, "messages": [{"role": "user", "content": prompt}]})
        return d["choices"][0]["message"]["content"]
    if prov == "gemini":
        d = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                  {"x-goog-api-key": key},
                  {"contents": [{"parts": [{"text": prompt}]}],
                   "generationConfig": {"temperature": 0}})
        return d["candidates"][0]["content"]["parts"][0]["text"]
    raise ValueError(f"不支援的 LLM_PROVIDER：{prov}")
