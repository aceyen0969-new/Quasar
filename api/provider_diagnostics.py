import asyncio
import hmac
import os

from aiohttp import web

from ai.providers import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    gemini_client,
    GROQ_API_KEY,
    GROQ_MODEL,
    groq_client,
    OPENROUTER_API_KEY,
    OPENROUTER_MODEL,
    openrouter_client,
)


async def groq_diagnostic_handler(request):
    expected_token = os.getenv("QUASAR_DIAGNOSTIC_TOKEN", "")
    authorization = request.headers.get("Authorization", "")
    supplied_token = authorization.removeprefix("Bearer ").strip()

    if not expected_token or not supplied_token or not hmac.compare_digest(
        supplied_token,
        expected_token,
    ):
        return web.json_response(
            {"error": "Unauthorized."},
            status=401,
            headers={"Cache-Control": "no-store"},
        )

    if not GROQ_API_KEY or groq_client is None:
        return web.json_response(
            {
                "provider": "Groq",
                "status": "not_configured",
                "model": GROQ_MODEL,
            },
            status=503,
            headers={"Cache-Control": "no-store"},
        )

    try:
        response = await asyncio.wait_for(
            asyncio.to_thread(
                groq_client.chat.completions.create,
                model=GROQ_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a connectivity test. Reply with exactly: GROQ_OK",
                    },
                    {"role": "user", "content": "Reply with exactly: GROQ_OK"},
                ],
                max_tokens=512,
            ),
            timeout=25,
        )

        choices = getattr(response, "choices", None) or []
        if not choices:
            return web.json_response(
                {
                    "provider": "Groq",
                    "status": "failed",
                    "model": GROQ_MODEL,
                    "diagnostic": {
                        "choice_count": 0,
                        "response_id": getattr(response, "id", None),
                    },
                    "error": "Groq returned no choices.",
                },
                status=502,
                headers={"Cache-Control": "no-store"},
            )

        choice = choices[0]
        message = getattr(choice, "message", None)
        content = getattr(message, "content", None) if message else None
        refusal = getattr(message, "refusal", None) if message else None
        tool_calls = getattr(message, "tool_calls", None) if message else None

        diagnostic = {
            "choice_count": len(choices),
            "finish_reason": getattr(choice, "finish_reason", None),
            "content_is_null": content is None,
            "content_length": len(content) if isinstance(content, str) else None,
            "refusal_present": bool(refusal),
            "tool_call_count": len(tool_calls) if tool_calls else 0,
            "response_id": getattr(response, "id", None),
        }

        if not isinstance(content, str) or not content.strip():
            return web.json_response(
                {
                    "provider": "Groq",
                    "status": "failed",
                    "model": GROQ_MODEL,
                    "diagnostic": diagnostic,
                    "error": "Groq returned no text content.",
                },
                status=502,
                headers={"Cache-Control": "no-store"},
            )

        return web.json_response(
            {
                "provider": "Groq",
                "status": "online",
                "model": GROQ_MODEL,
                "test_response": content.strip()[:100],
                "diagnostic": diagnostic,
            },
            headers={"Cache-Control": "no-store"},
        )

    except asyncio.TimeoutError:
        return web.json_response(
            {
                "provider": "Groq",
                "status": "failed",
                "model": GROQ_MODEL,
                "error": "Request timed out after 25 seconds.",
            },
            status=502,
            headers={"Cache-Control": "no-store"},
        )
    except Exception as error:
        detail = str(error)
        if GROQ_API_KEY:
            detail = detail.replace(GROQ_API_KEY, "[REDACTED]")
        return web.json_response(
            {
                "provider": "Groq",
                "status": "failed",
                "model": GROQ_MODEL,
                "error_type": type(error).__name__,
                "detail": detail[:300],
            },
            status=502,
            headers={"Cache-Control": "no-store"},
        )



async def openrouter_diagnostic_handler(request):
    expected_token = os.getenv("QUASAR_DIAGNOSTIC_TOKEN", "")
    authorization = request.headers.get("Authorization", "")
    supplied_token = authorization.removeprefix("Bearer ").strip()

    if not expected_token or not supplied_token or not hmac.compare_digest(
        supplied_token,
        expected_token,
    ):
        return web.json_response(
            {"error": "Unauthorized."},
            status=401,
            headers={"Cache-Control": "no-store"},
        )

    if not OPENROUTER_API_KEY or openrouter_client is None:
        return web.json_response(
            {
                "provider": "OpenRouter",
                "status": "not_configured",
                "model": OPENROUTER_MODEL,
            },
            status=503,
            headers={"Cache-Control": "no-store"},
        )

    try:
        response = await asyncio.wait_for(
            asyncio.to_thread(
                openrouter_client.chat.completions.create,
                model=OPENROUTER_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a connectivity test. Reply with exactly: OPENROUTER_OK",
                    },
                    {"role": "user", "content": "Reply with exactly: OPENROUTER_OK"},
                ],
                max_tokens=128,
            ),
            timeout=35,
        )

        choices = getattr(response, "choices", None) or []
        if not choices:
            return web.json_response(
                {
                    "provider": "OpenRouter",
                    "status": "failed",
                    "model": OPENROUTER_MODEL,
                    "diagnostic": {
                        "choice_count": 0,
                        "response_id": getattr(response, "id", None),
                    },
                    "error": "OpenRouter returned no choices.",
                },
                status=502,
                headers={"Cache-Control": "no-store"},
            )

        choice = choices[0]
        message = getattr(choice, "message", None)
        content = getattr(message, "content", None) if message else None
        refusal = getattr(message, "refusal", None) if message else None
        tool_calls = getattr(message, "tool_calls", None) if message else None

        diagnostic = {
            "choice_count": len(choices),
            "finish_reason": getattr(choice, "finish_reason", None),
            "content_is_null": content is None,
            "content_length": len(content) if isinstance(content, str) else None,
            "refusal_present": bool(refusal),
            "tool_call_count": len(tool_calls) if tool_calls else 0,
            "response_id": getattr(response, "id", None),
        }

        if not isinstance(content, str) or not content.strip():
            return web.json_response(
                {
                    "provider": "OpenRouter",
                    "status": "failed",
                    "model": OPENROUTER_MODEL,
                    "diagnostic": diagnostic,
                    "error": "OpenRouter returned no text content.",
                },
                status=502,
                headers={"Cache-Control": "no-store"},
            )

        return web.json_response(
            {
                "provider": "OpenRouter",
                "status": "online",
                "model": OPENROUTER_MODEL,
                "test_response": content.strip()[:100],
                "diagnostic": diagnostic,
            },
            headers={"Cache-Control": "no-store"},
        )

    except asyncio.TimeoutError:
        return web.json_response(
            {
                "provider": "OpenRouter",
                "status": "failed",
                "model": OPENROUTER_MODEL,
                "error": "Request timed out after 35 seconds.",
            },
            status=502,
            headers={"Cache-Control": "no-store"},
        )
    except Exception as error:
        detail = str(error)
        if OPENROUTER_API_KEY:
            detail = detail.replace(OPENROUTER_API_KEY, "[REDACTED]")
        return web.json_response(
            {
                "provider": "OpenRouter",
                "status": "failed",
                "model": OPENROUTER_MODEL,
                "error_type": type(error).__name__,
                "detail": detail[:300],
            },
            status=502,
            headers={"Cache-Control": "no-store"},
        )



async def gemini_diagnostic_handler(request):
    expected_token = os.getenv("QUASAR_DIAGNOSTIC_TOKEN", "")
    authorization = request.headers.get("Authorization", "")
    supplied_token = authorization.removeprefix("Bearer ").strip()

    if not expected_token or not supplied_token or not hmac.compare_digest(
        supplied_token,
        expected_token,
    ):
        return web.json_response(
            {"error": "Unauthorized."},
            status=401,
            headers={"Cache-Control": "no-store"},
        )

    if not GEMINI_API_KEY or gemini_client is None:
        return web.json_response(
            {
                "provider": "Gemini",
                "status": "not_configured",
                "model": GEMINI_MODEL,
            },
            status=503,
            headers={"Cache-Control": "no-store"},
        )

    try:
        response = await asyncio.wait_for(
            asyncio.to_thread(
                gemini_client.models.generate_content,
                model=GEMINI_MODEL,
                contents="Reply with exactly: GEMINI_OK",
                config={"max_output_tokens": 32},
            ),
            timeout=25,
        )

        content = getattr(response, "text", None)

        if not isinstance(content, str) or not content.strip():
            return web.json_response(
                {
                    "provider": "Gemini",
                    "status": "failed",
                    "model": GEMINI_MODEL,
                    "error": "Gemini returned no text content.",
                },
                status=502,
                headers={"Cache-Control": "no-store"},
            )

        return web.json_response(
            {
                "provider": "Gemini",
                "status": "online",
                "model": GEMINI_MODEL,
                "test_response": content.strip()[:100],
            },
            headers={"Cache-Control": "no-store"},
        )

    except asyncio.TimeoutError:
        return web.json_response(
            {
                "provider": "Gemini",
                "status": "failed",
                "model": GEMINI_MODEL,
                "error": "Request timed out after 25 seconds.",
            },
            status=502,
            headers={"Cache-Control": "no-store"},
        )
    except Exception as error:
        detail = str(error)
        if GEMINI_API_KEY:
            detail = detail.replace(GEMINI_API_KEY, "[REDACTED]")
        return web.json_response(
            {
                "provider": "Gemini",
                "status": "failed",
                "model": GEMINI_MODEL,
                "error_type": type(error).__name__,
                "detail": detail[:300],
            },
            status=502,
            headers={"Cache-Control": "no-store"},
        )
