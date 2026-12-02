import time


PROVIDER_NAMES = ("Gemini", "Claude", "OpenRouter", "Groq")

providers = {
    name: {
        "status": "unknown",
        "available": False,
        "configured": None,
        "retry_at": 0
    }
    for name in PROVIDER_NAMES
}


def mark_not_configured(provider_name):
    if provider_name not in providers:
        return

    providers[provider_name].update({
        "status": "not_configured",
        "available": False,
        "configured": False,
        "retry_at": 0
    })


def mark_success(provider_name):
    if provider_name not in providers:
        return

    providers[provider_name].update({
        "status": "online",
        "available": True,
        "configured": True,
        "retry_at": 0
    })


def mark_failure(provider_name, retry_seconds=None):
    if provider_name not in providers:
        return

    retry_at = (
        time.time() + retry_seconds
        if retry_seconds is not None and retry_seconds > 0
        else 0
    )

    providers[provider_name].update({
        "status": "offline",
        "available": False,
        "configured": True,
        "retry_at": retry_at
    })


def is_available(provider_name):
    if provider_name not in providers:
        return False

    provider = providers[provider_name]

    if provider["status"] == "not_configured":
        return False

    if provider["status"] == "unknown":
        return True

    retry_at = provider["retry_at"]

    if retry_at > 0:
        if time.time() >= retry_at:
            provider["status"] = "unknown"
            provider["available"] = False
            provider["retry_at"] = 0
            return True

        return False

    return provider["available"]


def any_provider_available():
    return any(
        provider["status"] == "online" and is_available(name)
        for name, provider in providers.items()
    )


def get_status():
    result = {}

    for provider_name, provider in providers.items():
        if (
            provider["retry_at"] > 0
            and time.time() >= provider["retry_at"]
        ):
            provider["status"] = "unknown"
            provider["available"] = False
            provider["retry_at"] = 0

        result[provider_name] = {
            "configured": provider["configured"],
            "available": provider["available"],
            "status": provider["status"]
        }

    return result


def get_ai_status():
    return "online" if any_provider_available() else "offline"
