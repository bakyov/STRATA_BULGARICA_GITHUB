"""Free-only OpenRouter gateway. No automatic paid fallback."""
import json
import os
import urllib.request
import urllib.error
import time

BASE = "https://openrouter.ai/api/v1"

def request(path, payload=None):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is missing")
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    req = urllib.request.Request(BASE + path, headers=headers,
        data=None if payload is None else json.dumps(payload).encode("utf-8"))
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError("OpenRouter HTTP " + str(exc.code)) from None

def free_models():
    result = []
    for model in request("/models").get("data", []):
        ident = model.get("id", "")
        price = model.get("pricing", {})
        try:
            zero = all(float(price[k]) == 0 for k in ("prompt", "completion"))
            extras = all(float(v) == 0 for v in price.values())
        except (ValueError, TypeError, KeyError):
            continue
        if ident.endswith(":free") and zero and extras:
            result.append(ident)
    return sorted(result)

def complete(model, messages, max_tokens=800):
    if model not in free_models():
        raise ValueError("Model is not verified free")
    result = request("/chat/completions", {
        "model": model, "messages": messages, "max_tokens": max_tokens,
        "temperature": 0, "provider": {"allow_fallbacks": False,
        "max_price": {"prompt": 0, "completion": 0}}
    })
    return result["choices"][0]["message"]["content"]

if __name__ == "__main__":
    models = free_models()
    if not models:
        raise SystemExit("No verified free models available")
    print("Verified free model count:", len(models))
    for model in models[:3]:
        try:
            answer = complete(model, [{"role": "user", "content": "Reply only: STRATA_OK"}], 32)
            if answer.strip() == "STRATA_OK":
                print("Free inference smoke test passed:", model)
                break
        except RuntimeError:
            time.sleep(4)
    else:
        raise SystemExit("Free inference smoke test failed")
