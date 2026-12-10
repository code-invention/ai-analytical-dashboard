"""The fair-share limiter in front of each provider call of a chat turn (REQ-081, AIAD-449).

One `acquire` per call: no wait, no retry. A refusal is `FairShareExceeded`; the API answers 429
with `Retry-After` (first call of the turn) or ends the stream with an error event (later).
No prompt text goes to a log.
"""

import asyncio
import json
import logging
import math
from collections.abc import Sequence
from contextvars import ContextVar

from langchain_core.messages import AIMessage, BaseMessage

from aiad.agent.fair_share import FairShareExceeded, FairShareLimiter

logger = logging.getLogger(__name__)

# Allowance for the answer of one call: the provider layer sets no max-output-tokens value.
OUTPUT_ALLOWANCE_TOKENS = 1000
CHARS_PER_TOKEN = 4


# The route sets this future in the task that runs the turn. The first `acquire` of the turn
# resolves it: `None` when granted, the `Retry-After` seconds when refused.
FIRST_CALL: ContextVar["asyncio.Future[int | None] | None"] = ContextVar("first_call", default=None)


def _report_first_call(outcome: int | None) -> None:
    signal = FIRST_CALL.get()
    if signal is not None and not signal.done():
        signal.set_result(outcome)


def estimate_tokens(messages: Sequence[BaseMessage]) -> int:
    """Rough tokens of one call: prompt characters / 4, plus the output allowance (no tokenizer)."""
    chars = 0
    for message in messages:
        content = message.content
        chars += len(content if isinstance(content, str) else json.dumps(content))
        if isinstance(message, AIMessage):
            chars += len(json.dumps(message.tool_calls, default=str))
    return chars // CHARS_PER_TOKEN + 1 + OUTPUT_ALLOWANCE_TOKENS


def retry_after_seconds(error: FairShareExceeded) -> int:
    """The `Retry-After` value: whole seconds, rounded up, minimum 1."""
    return max(1, math.ceil(error.retry_after))


class ProviderGate:
    """Per tenant: `await gate(prompt)` before a provider call."""

    def __init__(self, limiter: FairShareLimiter, tenant: str) -> None:
        self._limiter = limiter
        self._tenant = tenant

    async def __call__(self, messages: Sequence[BaseMessage]) -> None:
        tokens = estimate_tokens(messages)
        if tokens > self._limiter.limit:
            # The provider budget is the hard bound: cap the estimate, do not fail the turn.
            logger.warning(
                "token estimate %d is above AI_PROVIDER_TPM_LIMIT; capped at %d",
                tokens,
                self._limiter.limit,
            )
            tokens = self._limiter.limit
        try:
            self._limiter.acquire(self._tenant, tokens)
        except FairShareExceeded as error:
            _report_first_call(retry_after_seconds(error))
            raise
        _report_first_call(None)
