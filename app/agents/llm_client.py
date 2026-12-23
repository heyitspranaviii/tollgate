import os, time
import httpx

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
URL = "https://api.groq.com/openai/v1/chat/completions"


def chat(messages, tools=None, retries=4):
    """One model call. Returns (assistant_message, total_tokens)."""
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not set")
    body = {"model": MODEL, "messages": messages, "temperature": 0}
    if MODEL.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = os.getenv("GROQ_REASONING", "low")
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"

    for attempt in range(retries):
        res = httpx.post(URL, json=body, timeout=60,
                         headers={"Authorization": f"Bearer {GROQ_API_KEY}"})
        retryable = (res.status_code == 429 or res.status_code >= 500
                     or (res.status_code == 400 and "tool_use_failed" in res.text))
        if retryable:
            time.sleep(2 * (attempt + 1))
            continue
        if res.status_code >= 400:
            raise RuntimeError(f"Groq error {res.status_code}:{res.text}")
        data = res.json()
        return data["choices"][0]["message"], data.get("usage", {}).get("total_tokens", 0)
    raise RuntimeError("LLM unavailable after retries")