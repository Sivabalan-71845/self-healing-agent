"""
llm.py - ONE small wrapper around the LLM so the rest of the code never cares
which provider is used. Provider/model/temperature come from config.yaml.

Features:
  * Gemini (REST) and Claude (REST) - chosen in config
  * temperature 0 + seed  -> reproducible
  * JSON-only answers, robust JSON parsing
  * retries with back-off, then fallback model if the primary is overloaded
  * token counting per call (for usage.json)
  * optional disk cache: same prompt -> same answer (replayable runs)
"""
import hashlib
import json
import os
import re
import time

import requests


class LLMError(Exception):
    pass


class LLM:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.provider = cfg["provider"]
        p = cfg[self.provider]
        self.models = [p["model"]] + list(p.get("fallback_models", []))
        self.api_key = os.getenv(p["api_key_env"], "").strip()
        if not self.api_key:
            raise LLMError(f"Missing API key: set {p['api_key_env']} in .env")
        self.cache_dir = cfg.get("cache_dir") or ""
        self.calls = []  # one record per LLM call -> usage.json

    # ------------------------------------------------------------------ public
    def ask_json(self, system: str, user: str, step: str) -> dict:
        """Send a prompt, return the parsed JSON answer."""
        key = hashlib.sha256((self.provider + "|".join(self.models) + system + user).encode()).hexdigest()
        cached = self._cache_get(key)
        if cached:
            self.calls.append({**cached["usage"], "step": step, "cached": True})
            return cached["data"]

        last_err = None
        for model in self.models:
            for attempt in range(self.cfg["max_retries"]):
                t0 = time.time()
                try:
                    text, usage = self._call(model, system, user)
                    data = parse_json(text)
                    usage.update(model=model, step=step, cached=False, seconds=round(time.time() - t0, 2))
                    self.calls.append(usage)
                    self._cache_put(key, {"data": data, "usage": usage})
                    return data
                except _Retryable as e:
                    last_err = e
                    time.sleep(min(30, 3 * (2 ** attempt)))
                except ValueError as e:  # bad JSON -> retry same model once more
                    last_err = e
                except LLMError as e:    # e.g. model not available -> try next model
                    last_err = e
                    break
        raise LLMError(f"All models failed for step '{step}': {last_err}")

    # --------------------------------------------------------------- providers
    def _call(self, model, system, user):
        if self.provider == "gemini":
            return self._gemini(model, system, user)
        if self.provider == "claude":
            return self._claude(model, system, user)
        raise LLMError(f"Unknown provider {self.provider}")

    def _post(self, url, headers, body):
        try:
            r = requests.post(url, headers=headers, json=body, timeout=self.cfg["request_timeout_s"])
        except requests.RequestException as e:
            raise _Retryable(str(e))
        if r.status_code in (429, 500, 502, 503, 504):
            raise _Retryable(f"HTTP {r.status_code}: {r.text[:200]}")
        if r.status_code != 200:
            raise LLMError(f"HTTP {r.status_code}: {r.text[:400]}")
        return r.json()

    def _gemini(self, model, system, user):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": self.cfg["temperature"],
                "seed": self.cfg["seed"],
                "maxOutputTokens": self.cfg["max_output_tokens"],
                "responseMimeType": "application/json",
            },
        }
        j = self._post(url, {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}, body)
        try:
            parts = j["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        except (KeyError, IndexError):
            raise _Retryable(f"Empty Gemini response: {str(j)[:200]}")
        u = j.get("usageMetadata", {})
        return text, {
            "model_version": j.get("modelVersion", model),
            "input_tokens": u.get("promptTokenCount", 0),
            "output_tokens": u.get("candidatesTokenCount", 0),
            "thinking_tokens": u.get("thoughtsTokenCount", 0),
            "total_tokens": u.get("totalTokenCount", 0),
        }

    def _claude(self, model, system, user):
        body = {
            "model": model,
            "max_tokens": self.cfg["max_output_tokens"],
            "temperature": self.cfg["temperature"],
            "system": system,
            "messages": [{"role": "user", "content": user + "\n\nReply with ONE JSON object only."}],
        }
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        j = self._post("https://api.anthropic.com/v1/messages", headers, body)
        text = "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text")
        u = j.get("usage", {})
        i, o = u.get("input_tokens", 0), u.get("output_tokens", 0)
        return text, {"model_version": j.get("model", model), "input_tokens": i, "output_tokens": o,
                      "thinking_tokens": 0, "total_tokens": i + o}

    # ------------------------------------------------------------------- cache
    def _cache_get(self, key):
        if not self.cache_dir:
            return None
        f = os.path.join(self.cache_dir, key + ".json")
        if os.path.exists(f):
            with open(f, encoding="utf-8") as fh:
                return json.load(fh)
        return None

    def _cache_put(self, key, value):
        if not self.cache_dir:
            return
        os.makedirs(self.cache_dir, exist_ok=True)
        with open(os.path.join(self.cache_dir, key + ".json"), "w", encoding="utf-8") as fh:
            json.dump(value, fh)


class _Retryable(Exception):
    pass


def parse_json(text: str) -> dict:
    """Parse JSON even if the model wrapped it in ``` fences or added chatter."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start:end + 1])
        raise ValueError("LLM did not return JSON")
