import asyncio
import hmac
import os

from aiohttp import web

from ai.providers import GROQ_API_KEY, GROQ_MODEL, ask_groq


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

    if not GROQ_API_KEY:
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
        answer = await asyncio.wait_for(
            ask_groq(
                "Reply with exactly: GROQ_OK",
                system_prompt="You are a connectivity test. Reply with exactly: GROQ_OK",
                max_output_tokens=16,
            ),
            timeout=20,
        )

        return web.json_response(
            {
                "provider": "Groq",
                "status": "online",
                "model": GROQ_MODEL,
                "test_response": answer.strip()[:100],
            },
            headers={"Cache-Control": "no-store"},
        )
    except asyncio.TimeoutError:
        return web.json_response(
            {
                "provider": "Groq",
                "status": "failed",
                "model": GROQ_MODEL,
                "error": "Request timed out after 20 seconds.",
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
