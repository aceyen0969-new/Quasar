import asyncio
import os
import time
from collections import deque
from datetime import datetime, timezone


GLOBAL_REQUESTS = deque()
DAILY_REQUESTS = 0
DAILY_ESTIMATED_TOKENS = 0
CURRENT_DAY = None
AI_SEMAPHORE = asyncio.Semaphore(
    max(1, int(os.getenv("QUASAR_MAX_CONCURRENT_AI_REQUESTS", "3")))
)


def _utc_day(now):
    return datetime.fromtimestamp(
        now,
        timezone.utc,
    ).date().isoformat()


def _reset_daily_budget_if_needed(now):
    global DAILY_REQUESTS
    global DAILY_ESTIMATED_TOKENS
    global CURRENT_DAY

    day = _utc_day(now)

    if CURRENT_DAY != day:
        CURRENT_DAY = day
        DAILY_REQUESTS = 0
        DAILY_ESTIMATED_TOKENS = 0


def estimate_tokens(text):
    return max(1, (len(text) + 3) // 4)


def reserve_request(
    prompt,
    history,
    system_prompt,
    max_output_tokens=512,
    now=None,
):
    global DAILY_REQUESTS
    global DAILY_ESTIMATED_TOKENS

    now = time.time() if now is None else now
    _reset_daily_budget_if_needed(now)

    while GLOBAL_REQUESTS and now - GLOBAL_REQUESTS[0] >= 60:
        GLOBAL_REQUESTS.popleft()

    global_limit = max(
        1,
        int(os.getenv("QUASAR_GLOBAL_REQUESTS_PER_MINUTE", "60")),
    )
    daily_request_limit = max(
        1,
        int(os.getenv("QUASAR_DAILY_REQUEST_BUDGET", "500")),
    )
    daily_token_limit = max(
        1,
        int(os.getenv("QUASAR_DAILY_TOKEN_BUDGET", "150000")),
    )
    provider_attempts = max(
        1,
        int(os.getenv("QUASAR_MAX_PROVIDER_ATTEMPTS", "4")),
    )

    input_text = system_prompt + prompt + "".join(
        item.get("content", "")
        for item in history
        if isinstance(item, dict)
    )
    estimated_tokens = (
        estimate_tokens(input_text)
        + max_output_tokens * provider_attempts
    )

    if len(GLOBAL_REQUESTS) >= global_limit:
        return False, "global_rate_limit"

    if DAILY_REQUESTS >= daily_request_limit:
        return False, "daily_request_budget"

    if DAILY_ESTIMATED_TOKENS + estimated_tokens > daily_token_limit:
        return False, "daily_token_budget"

    GLOBAL_REQUESTS.append(now)
    DAILY_REQUESTS += 1
    DAILY_ESTIMATED_TOKENS += estimated_tokens

    return True, {
        "estimated_tokens": estimated_tokens,
        "daily_requests": DAILY_REQUESTS,
        "daily_estimated_tokens": DAILY_ESTIMATED_TOKENS,
    }


def reset_usage_state():
    global DAILY_REQUESTS
    global DAILY_ESTIMATED_TOKENS
    global CURRENT_DAY

    GLOBAL_REQUESTS.clear()
    DAILY_REQUESTS = 0
    DAILY_ESTIMATED_TOKENS = 0
    CURRENT_DAY = None