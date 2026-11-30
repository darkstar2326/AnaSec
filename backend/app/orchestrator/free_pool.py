"""
Clients for the two free-tier gateways that make up the 9B-token pool:

- FreeLLMAPI (https://github.com/tashfeenahmed/freellmapi) — self-hosted
  router over ~635 free endpoints across 34 providers. Local API at
  http://localhost:3001/v1, OpenAI-compatible. On a successful completion
  it sets `X-Routed-Via: <platform>/<model>`. On exhaustion it returns 429
  with `Retry-After` and an OpenAI-style `error.code: "quota_exceeded"`
  body (docs/en/api/01-rest-api.md).
- OmniRoute (https://github.com/cheaper-inference/OmniRoute) — self-hosted
  AI gateway over 150+ free providers. Local API at
  http://localhost:20128/v1, OpenAI-compatible. It does NOT use
  `X-Routed-Via` — it sets `X-OmniRoute-Provider` / `X-OmniRoute-Model`
  (and a combined `X-OmniRoute-Decision: strategy=...; provider=...;
  latency_ms=...` header) on non-streaming success
  (docs/reference/API_REFERENCE.md).

Both speak the same /chat/completions shape with a Bearer key — the
gateway's OWN issued key, from its dashboard/Keys page, NOT your
underlying provider keys. Those get connected through each tool's own
setup first (e.g. `npx freellmapi keys add <platform>`, or OmniRoute's
`configure`/dashboard) before either gateway can route anything.
"""
import asyncio
import itertools
import logging

import httpx

from ..config import settings

logger = logging.getLogger("ana.free_pool")


class FreePoolError(Exception):
    pass


class UsageTracker:
    """
    Tracks tokens actually spent through each gateway, from the `usage`
    object every OpenAI-compatible response includes. This is Ana's own
    running count since the backend started — not each gateway's
    account-wide total. FreeLLMAPI happens to also expose a real
    account-wide monthly total via GET /v1/usage (used preferentially by
    get_combined_usage below); OmniRoute does not expose an equivalent
    reachable with a plain Bearer key, so its count here is the only
    number Ana has for it.
    """

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self.tokens_by_provider: dict[str, int] = {}

    async def record(self, provider_name: str, total_tokens: int) -> None:
        if total_tokens <= 0:
            return
        async with self._lock:
            self.tokens_by_provider[provider_name] = (
                self.tokens_by_provider.get(provider_name, 0) + total_tokens
            )

    async def snapshot(self) -> dict[str, int]:
        async with self._lock:
            return dict(self.tokens_by_provider)


usage_tracker = UsageTracker()


def _freellmapi_routed_via(headers: httpx.Headers) -> str | None:
    return headers.get("X-Routed-Via")


def _omniroute_routed_via(headers: httpx.Headers) -> str | None:
    provider = headers.get("X-OmniRoute-Provider")
    model = headers.get("X-OmniRoute-Model")
    if provider and model:
        return f"{provider}/{model}"
    return headers.get("X-OmniRoute-Decision")  # e.g. "strategy=single; provider=...; latency_ms=..."


class _Provider:
    def __init__(self, name: str, base_url: str, api_key: str, model: str, routed_via_fn):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self._routed_via_fn = routed_via_fn

    async def chat(
        self, messages: list[dict], temperature: float = 0.3, max_tokens: int = 4096
    ) -> tuple[str, str | None]:
        """Returns (content, routed_via) — routed_via is the gateway's own
        routing-info header, parsed per its actual format, or None if it
        didn't send one."""
        if not self.api_key:
            raise FreePoolError(f"{self.name}: no API key configured")
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    # Without an explicit cap, some routed models (especially
                    # "thinking" models that emit chain-of-thought as
                    # reasoning_content before the final answer) can exhaust
                    # the gateway's own default budget on reasoning alone and
                    # return a truncated or flat-out empty `content` field —
                    # which silently produced an empty writeup earlier.
                    "max_tokens": max_tokens,
                },
            )
            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After")
                raise FreePoolError(
                    f"{self.name}: rate-limited/exhausted (429), Retry-After={retry_after}"
                )
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            routed_via = self._routed_via_fn(resp.headers)
            total_tokens = (data.get("usage") or {}).get("total_tokens", 0)
            await usage_tracker.record(self.name, total_tokens)
            return content, routed_via


class FreePoolRouter:
    """
    Round-robins + fails over between FreeLLMAPI and OmniRoute so the 9B
    token allowance is spread across both pools instead of hammering one.
    """

    def __init__(self) -> None:
        self.providers = [
            _Provider(
                "freellmapi",
                settings.FREELLMAPI_BASE_URL,
                settings.FREELLMAPI_API_KEY,
                settings.FREELLMAPI_MODEL,
                _freellmapi_routed_via,
            ),
            _Provider(
                "omniroute",
                settings.OMNIROUTE_BASE_URL,
                settings.OMNIROUTE_API_KEY,
                settings.OMNIROUTE_MODEL,
                _omniroute_routed_via,
            ),
        ]
        self._cycle = itertools.cycle(self.providers)

    async def chat(
        self, messages: list[dict], temperature: float = 0.3, max_tokens: int = 4096
    ) -> tuple[str, str]:
        """
        Returns (provider_label, content). provider_label is e.g.
        "freellmapi" or "freellmapi (groq/deepseek-r1-distill-llama-70b)"
        when the gateway reports the real route. Tries each gateway once.
        """
        errors = []
        for _ in range(len(self.providers)):
            provider = next(self._cycle)
            try:
                content, routed_via = await provider.chat(messages, temperature, max_tokens)
                if not content or not content.strip():
                    # A routed model returned a técnically-successful response
                    # with no actual content (seen with reasoning models that
                    # spend their whole budget on reasoning_content) — treat
                    # that as a failure and fail over, rather than handing
                    # the caller an empty string as if it were a real answer.
                    raise FreePoolError(f"{provider.name} returned empty content")
                label = f"{provider.name} ({routed_via})" if routed_via else provider.name
                return label, content
            except Exception as exc:  # noqa: BLE001 - deliberately broad, we fail over
                logger.warning("free pool provider %s failed: %s", provider.name, exc)
                errors.append(f"{provider.name}: {exc}")
        raise FreePoolError(
            "All free-pool gateways failed (check they're running locally and have "
            "at least one provider connected): " + "; ".join(errors)
        )


free_pool = FreePoolRouter()


async def _freellmapi_account_usage() -> dict | None:
    """
    Hits FreeLLMAPI's GET /v1/usage (confirmed in its docs to work with the
    same unified proxy key) for its real, account-wide monthly total.
    Returns None if unreachable/misconfigured rather than raising — this
    feeds a dashboard widget, not a critical path.
    """
    if not settings.FREELLMAPI_API_KEY:
        return None
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{settings.FREELLMAPI_BASE_URL.rstrip('/')}/usage",
                headers={"Authorization": f"Bearer {settings.FREELLMAPI_API_KEY}"},
            )
            resp.raise_for_status()
            data = resp.json()
            return {
                "tokens": data.get("tokens", 0),
                "requests": data.get("requests", 0),
                "month": data.get("month"),
                "resets_at": data.get("resetsAt"),
                "source": "account_total",
            }
    except Exception as exc:  # noqa: BLE001
        logger.warning("could not fetch freellmapi account usage: %s", exc)
        return None


async def get_combined_usage() -> dict:
    """
    Returns the data behind Ana's top-bar token widget:
    {
      "used": int,              # best-known total tokens spent across both gateways
      "budget": int,            # settings.ANA_TOKEN_BUDGET — YOUR target, not an API-reported cap
      "freellmapi": {...} | None,
      "omniroute": {"tokens": int, "source": "tracked_by_ana"},
    }
    """
    tracked = await usage_tracker.snapshot()
    freellmapi_account = await _freellmapi_account_usage()

    freellmapi_info = freellmapi_account or {
        "tokens": tracked.get("freellmapi", 0),
        "source": "tracked_by_ana",
    }
    omniroute_info = {
        "tokens": tracked.get("omniroute", 0),
        "source": "tracked_by_ana",
    }

    used = freellmapi_info["tokens"] + omniroute_info["tokens"]
    return {
        "used": used,
        "budget": settings.ANA_TOKEN_BUDGET,
        "freellmapi": freellmapi_info,
        "omniroute": omniroute_info,
    }
