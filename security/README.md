# Quasar Public Chat Security Engine

The public website chat uses a hybrid security design. A native C++ extension extracts inexpensive text characteristics, while Python owns request history, risk scoring, rate limits, usage budgets, concurrency, and the final enforcement decision.

## Request flow

1. The aiohttp endpoint validates the request and applies its per-client request limit.
2. The C++ extension calculates text metrics such as repeated-character ratio, repeated-token ratio, symbol density, digit density, and token uniqueness.
3. Python combines those metrics with recent request frequency and repeated-message history.
4. The usage guard checks global request and estimated daily token budgets.
5. Approved requests enter a bounded AI concurrency slot and continue to the provider manager.

The detector does not call an AI model and does not consume model tokens.

## Initial operating mode

QUASAR_BOT_ENFORCEMENT defaults to monitor.

- monitor: suspicious activity is logged, but the risk score does not automatically block the request.
- enforce: requests with a risk score of 60 or higher are temporarily rejected.

The existing per-client limit of 8 requests per 60 seconds remains active in either mode. The global usage budgets also remain active in either mode.

Text characteristics are weak signals, not proof of automation. Random-looking text alone is never enough to classify a visitor as a bot.

## Usage controls

The following environment variables can override the defaults:

| Variable | Default | Purpose |
| --- | ---: | --- |
| QUASAR_GLOBAL_REQUESTS_PER_MINUTE | 60 | Maximum accepted public chat requests per process per minute |
| QUASAR_DAILY_REQUEST_BUDGET | 500 | Maximum accepted public chat requests per UTC day |
| QUASAR_DAILY_TOKEN_BUDGET | 150000 | Estimated daily input plus reserved output token budget |
| QUASAR_MAX_CONCURRENT_AI_REQUESTS | 3 | Maximum concurrent public AI calls |
| QUASAR_BOT_ENFORCEMENT | monitor | monitor or enforce |

The public chat also uses an output cap of 512 tokens per provider attempt and retains at most 8 history messages. The daily estimate reserves the output cap for each possible provider attempt.

Token usage is estimated from character count and includes a 512-token output reservation per request. It is a protective budget estimate, not the provider's exact billing measurement.

## Native build

requirements.txt includes an editable local package install. The root setup.py compiles security/native_detector.cpp as security._native_detector during dependency installation.

The existing standalone C++ language detector is separate and remains unchanged.

## Current limitations

The request histories, risk state, concurrency semaphore, and usage counters are process-local memory. They reset on restart and are not shared across multiple service instances. They are suitable as an initial single-instance protection layer, not as a durable distributed quota system.

Before enabling automatic bot restrictions on production or scaling to multiple instances, move counters and temporary client state to shared storage such as Redis/Valkey, validate the trusted-proxy IP handling, and tune the risk thresholds using observed false-positive rates.

The security engine is an additional layer. Provider-side quotas and billing alerts should also be configured independently.
