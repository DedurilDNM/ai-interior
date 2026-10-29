"""
Клиент VLM (картинка + текст → JSON) поверх OpenAI-совместимого API.

Провайдер-независимо: URL, модель и ключ — из .env (AI_API_BASE / AI_MODEL /
AI_API_KEY). Смена провайдера = три строки в .env, код не трогаем.

Сетевые решения (замерено на машине юзера, 2026-10-29):
* TLS-рукопожатие до некоторых хостов плавает 0.5–17 с → одна requests.Session
  на процесс (рукопожатие платим один раз), connect-таймаут большой.
* Бесплатные квоты отвечают 429 «перегружено» с Retry-After → ретраи с паузой.
* Нет баланса (402, у z.ai — 429 с кодом 1113) — ретраить бессмысленно.

Любой отказ → VLMUnavailable. Вызывающий код ОБЯЗАН пережить его: ИИ-проверка
необязательна, результат YOLO остаётся валидным и без неё.
"""

import base64
import json
import logging
import re
import threading
import time

import requests

logger = logging.getLogger(__name__)

# Коды «денег нет / квоты нет / не на этом тарифе» — ретраи не помогут.
# 1113 — z.ai, 402 — dahl и др., model_tariff_unavailable — NeuroAPI (503!).
QUOTA_ERROR_CODES = {"1113", "insufficient_quota", "model_tariff_unavailable"}


class VLMUnavailable(Exception):
    """ИИ сейчас недоступен (нет ключа/баланса, сеть, перегрузка, мусор в ответе)."""


def _error_body(resp):
    """Объект error из ответа. Gemini присылает его СПИСКОМ: [{"error": {...}}]."""
    try:
        body = resp.json()
    except Exception:
        return {}
    if isinstance(body, list):
        body = body[0] if body and isinstance(body[0], dict) else {}
    err = body.get("error") if isinstance(body, dict) else None
    return err if isinstance(err, dict) else {}


def _error_code(resp):
    err = _error_body(resp)
    return str(err.get("code") or err.get("type") or "")


def _retry_after(resp):
    """
    Сколько ждать перед повтором, сек (None — не сказали). Заголовок Retry-After
    (dahl, z.ai) или retryDelay в теле (Google: details[].retryDelay = "37s").
    Без этого ретраи Gemini ждали 10/20/30 с и упирались в тот же поминутный лимит.
    """
    try:
        return float(resp.headers.get("Retry-After", ""))
    except ValueError:
        pass
    for d in _error_body(resp).get("details") or []:
        delay = d.get("retryDelay") if isinstance(d, dict) else None
        if isinstance(delay, str) and delay.endswith("s"):
            try:
                return float(delay[:-1])
            except ValueError:
                pass
    return None


def parse_json_reply(text):
    """
    JSON из ответа модели. response_format=json_object с vision+thinking не
    гарантирован, поэтому терпим ```json-обёртку и текст вокруг объекта.
    """
    if not text:
        raise ValueError("empty reply")
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in reply")
    return json.loads(text[start:end + 1])


class VLMClient:
    def __init__(self, api_base, model, api_key, connect_timeout=90, read_timeout=240,
                 max_retries=3, max_wait_s=60, session=None, sleep=time.sleep):
        self.url = api_base.rstrip("/") + "/chat/completions"
        self.model = model
        self.api_key = api_key
        self.timeout = (connect_timeout, read_timeout)
        self.max_retries = max_retries
        self.max_wait_s = max_wait_s
        self._session = session or requests.Session()
        self._sleep = sleep
        # Session не потокобезопасна; парсинг идёт в одном фоновом потоке, но
        # страхуемся от параллельных вызовов.
        self._lock = threading.Lock()

    def is_configured(self):
        return bool(self.api_key and self.url and self.model)

    def ask_json(self, prompt, image_png):
        """
        Отправить PNG + промпт, вернуть (dict, meta). meta: latency_s, usage, attempts.
        Бросает VLMUnavailable.
        """
        if not self.is_configured():
            raise VLMUnavailable("AI не настроен (AI_API_KEY пуст)")
        data_url = "data:image/png;base64," + base64.b64encode(image_png).decode("ascii")
        payload = {
            "model": self.model,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": data_url}},
                {"type": "text", "text": prompt},
            ]}],
        }
        headers = {"Authorization": f"Bearer {self.api_key}",
                   "Content-Type": "application/json"}

        t0 = time.time()
        last_err = "unknown"
        for attempt in range(1, self.max_retries + 2):
            try:
                with self._lock:
                    resp = self._session.post(self.url, headers=headers, json=payload,
                                              timeout=self.timeout)
            except requests.RequestException as e:
                last_err = f"network: {type(e).__name__}"
                logger.warning(f"VLM attempt {attempt}: {last_err}")
                if attempt <= self.max_retries:
                    self._sleep(min(5 * attempt, self.max_wait_s))
                continue

            code = _error_code(resp) if resp.status_code != 200 else ""
            if resp.status_code == 402 or code in QUOTA_ERROR_CODES:
                raise VLMUnavailable(f"нет баланса/квоты (HTTP {resp.status_code} {code})")
            if resp.status_code in (401, 403):
                raise VLMUnavailable(f"ключ не принят (HTTP {resp.status_code})")
            if resp.status_code == 429 or resp.status_code >= 500:
                last_err = f"HTTP {resp.status_code} {code}".strip()
                logger.warning(f"VLM attempt {attempt}: {last_err}")
                wait = _retry_after(resp)
                if wait is not None and wait > self.max_wait_s:
                    # дневная квота (Gemini free: 20 запросов/сутки, retryDelay ~14 ч):
                    # ретраи её только сжигают — каждый повтор тоже запрос
                    raise VLMUnavailable(f"квота исчерпана, повтор через {wait / 3600:.1f} ч "
                                         f"(HTTP {resp.status_code})")
                if attempt <= self.max_retries:
                    if wait is None:
                        wait = 15.0 * attempt
                    self._sleep(min(max(wait, 1.0), self.max_wait_s))
                continue
            if resp.status_code != 200:
                raise VLMUnavailable(f"HTTP {resp.status_code} {code}: {resp.text[:200]}")

            try:
                body = resp.json()
                content = body["choices"][0]["message"].get("content") or ""
                parsed = parse_json_reply(content)
            except (ValueError, KeyError, IndexError) as e:
                raise VLMUnavailable(f"ответ модели не JSON: {e}")
            if not isinstance(parsed, dict):
                raise VLMUnavailable("ответ модели — не JSON-объект")
            meta = {"latency_s": round(time.time() - t0, 1),
                    "usage": body.get("usage"), "attempts": attempt}
            return parsed, meta

        raise VLMUnavailable(f"не удалось после {self.max_retries + 1} попыток: {last_err}")


_client = None


def get_client():
    """Клиент из настроек, один на процесс (одна Session)."""
    global _client
    if _client is None:
        from app.core.config import settings
        _client = VLMClient(settings.AI_API_BASE, settings.AI_MODEL, settings.AI_API_KEY)
    return _client
