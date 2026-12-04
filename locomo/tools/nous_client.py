import json
import time
import urllib.error
import urllib.request


def _stream(response):
    content = []
    for raw in response:
        line = raw.decode("utf-8", errors="replace").strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data or data == "[DONE]":
            continue
        chunk = json.loads(data)
        for choice in chunk.get("choices", []):
            delta = choice.get("delta", {})
            text = delta.get("content")
            if isinstance(text, str):
                content.append(text)
    return "".join(content)


def complete(endpoint, api_key, model, system, user, timeout=240, retries=3):
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": True,
        "include_reasoning": True,
        "reasoning_effort": "low",
        "max_tokens": 2048,
    }
    encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
    error = None
    for attempt in range(retries + 1):
        request = urllib.request.Request(endpoint, data=encoded, method="POST", headers={
            "Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
            "Accept": "text/event-stream", "User-Agent": "reliquary-locomo/1",
        })
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                text = _stream(response).strip()
            if not text:
                raise RuntimeError("empty model response")
            return text
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            error = exc
            retryable = not isinstance(exc, urllib.error.HTTPError) or exc.code in {408, 409, 429, 500, 502, 503, 504, 524}
            if attempt >= retries or not retryable:
                break
            time.sleep(min(30, 2 ** attempt))
    raise RuntimeError(str(error)) from error
