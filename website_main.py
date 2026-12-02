import os

from aiohttp import web

from api.website_chat import website_chat_handler
from api.provider_diagnostics import (
    gemini_diagnostic_handler,
    groq_diagnostic_handler,
    openrouter_diagnostic_handler,
)


def _allowed_origins():
    return {
        origin.strip().rstrip("/")
        for origin in os.getenv("QUASAR_WEBSITE_ORIGINS", "").split(",")
        if origin.strip()
    }


@web.middleware
async def cors_middleware(request, handler):
    origin = request.headers.get("Origin")
    allowed_origins = request.app["allowed_origins"]

    if request.method == "OPTIONS":
        response = web.Response(status=204)
    else:
        try:
            response = await handler(request)
        except web.HTTPException as error:
            response = error

    if origin and origin.rstrip("/") in allowed_origins:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Accept"
        response.headers["Access-Control-Max-Age"] = "600"
        response.headers["Vary"] = "Origin"
        response.headers["Cache-Control"] = "no-store"

    return response


async def health_handler(request):
    return web.json_response({"status": "ok", "service": "quasar-website-chat"})


def create_app():
    app = web.Application(
        client_max_size=16 * 1024,
        middlewares=[cors_middleware],
    )
    app["allowed_origins"] = _allowed_origins()
    app.router.add_get("/api/health", health_handler)
    app.router.add_post("/api/diagnostics/gemini", gemini_diagnostic_handler)
    app.router.add_post("/api/diagnostics/groq", groq_diagnostic_handler)
    app.router.add_post("/api/diagnostics/openrouter", openrouter_diagnostic_handler)
    app.router.add_post("/api/website-chat", website_chat_handler)
    return app


if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    web.run_app(create_app(), host="0.0.0.0", port=port)
