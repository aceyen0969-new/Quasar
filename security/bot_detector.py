import hashlib
import os
import time
from collections import deque

from security import _native_detector


CLIENT_STATE = {}
MAX_CLIENTS = 2000
REQUEST_WINDOW_SECONDS = 60
DUPLICATE_WINDOW_SECONDS = 600
MONITOR_THRESHOLD = 30
RESTRICT_THRESHOLD = 60


def _normalized_digest(message):
    normalized = " ".join(message.casefold().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _client_state(client_key, now):
    state = CLIENT_STATE.get(client_key)

    if state is None:
        if len(CLIENT_STATE) >= MAX_CLIENTS:
            oldest_key = min(
                CLIENT_STATE,
                key=lambda key: CLIENT_STATE[key]["updated_at"],
            )
            CLIENT_STATE.pop(oldest_key, None)

        state = {
            "requests": deque(),
            "messages": deque(),
            "updated_at": now,
        }
        CLIENT_STATE[client_key] = state

    state["updated_at"] = now
    return state


def evaluate_request(client_key, message, now=None):
    now = time.time() if now is None else now
    state = _client_state(client_key, now)

    while (
        state["requests"]
        and now - state["requests"][0] > REQUEST_WINDOW_SECONDS
    ):
        state["requests"].popleft()

    while (
        state["messages"]
        and now - state["messages"][0][0] > DUPLICATE_WINDOW_SECONDS
    ):
        state["messages"].popleft()

    metrics = _native_detector.analyze_text(message)
    digest = _normalized_digest(message)

    recent_requests = len(state["requests"])
    duplicate_count = sum(
        1 for _, previous_digest in state["messages"]
        if previous_digest == digest
    )

    state["requests"].append(now)
    state["messages"].append((now, digest))

    requests_last_10_seconds = sum(
        1 for timestamp in state["requests"]
        if now - timestamp <= 10
    )

    score = 0
    reasons = []

    if requests_last_10_seconds >= 5:
        score += 20
        reasons.append("high_short_window_frequency")

    if recent_requests >= 6:
        score += 20
        reasons.append("high_minute_frequency")

    if duplicate_count >= 2:
        score += 30
        reasons.append("repeated_message")

    if (
        metrics["text_length"] >= 20
        and metrics["repeated_character_ratio"] >= 0.40
    ):
        score += 10
        reasons.append("excessive_character_repetition")

    if (
        metrics["token_count"] >= 8
        and metrics["repeated_token_ratio"] >= 0.65
    ):
        score += 10
        reasons.append("excessive_token_repetition")

    if (
        metrics["text_length"] >= 24
        and metrics["symbol_ratio"] >= 0.60
    ):
        score += 10
        reasons.append("unusual_symbol_density")

    if (
        metrics["text_length"] >= 24
        and metrics["digit_ratio"] >= 0.75
    ):
        score += 5
        reasons.append("unusual_digit_density")

    score = min(score, 100)
    enforcement = os.getenv(
        "QUASAR_BOT_ENFORCEMENT",
        "monitor",
    ).strip().lower()

    if score >= RESTRICT_THRESHOLD and enforcement == "enforce":
        action = "restrict"
    elif score >= MONITOR_THRESHOLD:
        action = "monitor"
    else:
        action = "allow"

    return {
        "score": score,
        "action": action,
        "reasons": reasons,
        "metrics": metrics,
        "enforcement": enforcement,
    }


def reset_state():
    CLIENT_STATE.clear()