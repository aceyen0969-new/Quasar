import asyncio
import re
import time

from ai.providers import (
    ask_gemini,
    ask_claude,
    ask_openrouter,
    ask_groq,
    provider_is_configured
)

from ai.health import (
    mark_success,
    mark_failure,
    is_available,
    mark_not_configured,
    get_status
)


PROVIDERS = [
    ("Gemini", ask_gemini),
    ("Claude", ask_claude),
    ("OpenRouter", ask_openrouter),
    ("Groq", ask_groq)
]


PROVIDER_TIMEOUTS = {
    "Gemini": 20,
    "Claude": 5,
    "OpenRouter": 8,
    "Groq": 10
}


gemini_quota_reset_time = 0
_health_check_lock = asyncio.Lock()
_health_check_completed = False


async def check_provider_health(force=False):
    global _health_check_completed

    if _health_check_completed and not force:
        return get_status()

    async with _health_check_lock:
        if _health_check_completed and not force:
            return get_status()

        print("----------------------------------------")
        print("Running initial AI provider availability check...")

        async def probe(provider_name, provider_function):
            if not provider_is_configured(provider_name):
                mark_not_configured(provider_name)
                print(f"{provider_name}: not configured")
                return

            try:
                response = await asyncio.wait_for(
                    provider_function(
                        "Reply with exactly OK.",
                        system_prompt=(
                            "You are Quasar's provider connectivity check. "
                            "Reply with exactly OK."
                        ),
                        max_output_tokens=8
                    ),
                    timeout=15
                )

                if not isinstance(response, str) or not response.strip():
                    raise RuntimeError("Empty provider health response")

                mark_success(provider_name)
                print(f"{provider_name}: online")
            except Exception as error:
                mark_failure(provider_name, 60)
                print(
                    f"{provider_name}: offline "
                    f"({type(error).__name__})"
                )

        await asyncio.gather(
            *(probe(name, function) for name, function in PROVIDERS)
        )

        statuses = get_status()
        online = [
            name for name, status in statuses.items()
            if status["status"] == "online"
        ]
        offline = [
            name for name, status in statuses.items()
            if status["status"] == "offline"
        ]
        unconfigured = [
            name for name, status in statuses.items()
            if status["status"] == "not_configured"
        ]

        print("Initial AI provider availability check complete.")
        print(f"Online: {', '.join(online) if online else 'None'}")
        print(f"Offline: {', '.join(offline) if offline else 'None'}")
        print(
            "Not configured: "
            f"{', '.join(unconfigured) if unconfigured else 'None'}"
        )
        print("----------------------------------------")

        _health_check_completed = True
        return statuses


def extract_retry_seconds(error_text):
    patterns = [
        r"retryDelay['\"]?\s*:\s*['\"]?(\d+)s",
        r"retry\s+in\s+(\d+)\s*seconds?",
        r"retry\s+after\s+(\d+)\s*seconds?"
    ]

    for pattern in patterns:
        match = re.search(pattern, error_text, re.IGNORECASE)

        if match:
            return int(match.group(1))

    return None


def build_prompt(prompt, history):
    if not history:
        return prompt

    conversation_lines = []

    for message in history:
        role = message["role"]
        content = message["content"]

        if role == "user":
            conversation_lines.append(f"USER:\n{content}")
        elif role == "assistant":
            conversation_lines.append(f"ASSISTANT:\n{content}")

    conversation = "\n\n".join(conversation_lines)

    return f"""
{prompt}

PREVIOUS CONVERSATION
---------------------
{conversation}

IMPORTANT:
Use the previous conversation to understand references
such as "it", "that", "those", "the channels", "the role",
"what about that", and similar follow-up questions.

The previous conversation may have been answered by
a different AI provider.
Continue the conversation naturally as if you have been
the same assistant throughout.
"""


async def ask_ai(
    prompt,
    history=None,
    system_prompt=None,
    max_output_tokens=None,
):
    global gemini_quota_reset_time

    if history is None:
        history = []

    full_prompt = build_prompt(prompt, history)

    if gemini_quota_reset_time > 0:
        remaining = gemini_quota_reset_time - time.time()

        if remaining > 0:
            total_seconds = int(remaining)
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            seconds = total_seconds % 60

            print("----------------------------------------")
            print("Skipping Gemini because its quota is exhausted.")
            print(
                f"Gemini quota reset in "
                f"{hours}h {minutes}m {seconds}s"
            )
            print("----------------------------------------")
        else:
            gemini_quota_reset_time = 0

    errors = []

    for provider_name, provider_function in PROVIDERS:
        if (
            provider_name == "Gemini"
            and gemini_quota_reset_time > time.time()
        ):
            continue

        if not is_available(provider_name):
            print("----------------------------------------")
            print(
                f"Skipping {provider_name} "
                f"because it is unavailable."
            )
            print("----------------------------------------")
            continue

        print("----------------------------------------")
        print(f"Trying {provider_name}...")

        timeout = PROVIDER_TIMEOUTS.get(provider_name, 5)

        print(f"Timeout: {timeout} seconds")

        try:
            provider_kwargs = {}

            if system_prompt is not None:
                provider_kwargs["system_prompt"] = system_prompt

            if max_output_tokens is not None:
                provider_kwargs["max_output_tokens"] = max_output_tokens

            provider_call = (
                provider_function(full_prompt, **provider_kwargs)
                if provider_kwargs
                else provider_function(full_prompt)
            )

            answer = await asyncio.wait_for(
                provider_call,
                timeout=timeout
            )

            if not answer:
                raise RuntimeError(
                    f"{provider_name} returned an empty response."
                )

            mark_success(provider_name)

            print(f"{provider_name} responded successfully.")
            print("----------------------------------------")

            return {
                "answer": answer,
                "provider": provider_name
            }

        except asyncio.TimeoutError:
            error_text = (
                f"{provider_name} timed out "
                f"after {timeout} seconds."
            )

            errors.append(error_text)
            print(error_text)

            mark_failure(provider_name, 30)

            print("Trying next provider...")

        except Exception as e:
            error_text = str(e)
            errors.append(f"{provider_name}: {error_text}")

            print(f"{provider_name} failed.")
            print(f"Error: {error_text}")

            retry_seconds = extract_retry_seconds(error_text)

            cooldown = (
                retry_seconds
                if retry_seconds is not None and retry_seconds > 0
                else 30
            )

            mark_failure(provider_name, cooldown)

            if (
                provider_name == "Gemini"
                and retry_seconds is not None
                and retry_seconds > 0
            ):
                gemini_quota_reset_time = (
                    time.time() + retry_seconds
                )

                print(
                    "Gemini will be skipped "
                    "until its quota reset time."
                )

            print("Trying next provider...")

    print("----------------------------------------")
    print("All AI providers failed.")
    print("----------------------------------------")

    return {
        "answer": None,
        "provider": None,
        "errors": errors
    }