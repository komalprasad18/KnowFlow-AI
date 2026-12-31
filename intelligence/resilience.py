import logging
import math
import os
import random
import re
import time

from contextvars import ContextVar
from email.utils import parsedate_to_datetime
from threading import Lock

from security.access_control import AccessController


logger = logging.getLogger(__name__)


# =========================================================
# RETRY CONFIGURATION
# =========================================================

MAX_ATTEMPTS = 3

RETRY_WINDOW_SECONDS = 30

MAX_EXCERPTS = 2

MAX_EXCERPT_LENGTH = 1800


attempts = ContextVar(
    "attempts",
    default=()
)


# Process-local rate-limit cooldown

cooldown_until = 0.0

lock = Lock()


# =========================================================
# TEMPORARY FAILURE
# =========================================================

class TemporaryFailure(RuntimeError):

    def __init__(self, chunks, status):

        super().__init__(
            "Temporary generation failure"
        )

        self.chunks = chunks
        self.status = status


# =========================================================
# EXTRACT PROVIDER RETRY DELAY
# =========================================================

def retry_after(exc):

    response = getattr(
        exc,
        "response",
        None
    )

    headers = getattr(
        response,
        "headers",
        None
    ) or {}

    value = (
        headers.get("Retry-After")
        or headers.get("retry-after")
    )

    delays = [0.0]

    # HTTP Retry-After header

    if value:

        try:

            delays.append(float(value))

        except (TypeError, ValueError):

            try:

                retry_date = parsedate_to_datetime(
                    value
                )

                delays.append(
                    retry_date.timestamp() - time.time()
                )

            except (
                TypeError,
                ValueError,
                OverflowError,
                OSError
            ):

                pass

    # Structured Gemini retry information

    data = getattr(
        exc,
        "details",
        None
    )

    if isinstance(data, dict):

        data = data.get("error", data)

        if isinstance(data, dict):

            data = data.get("details", [])

    if isinstance(data, list):

        for item in data:

            if not isinstance(item, dict):
                continue

            match = re.fullmatch(
                r"(\d+(?:\.\d+)?)s",
                str(item.get("retryDelay"))
            )

            if match:

                delays.append(
                    float(match[1])
                )

    return max(
        delay
        for delay in delays
        if math.isfinite(delay)
    )


# =========================================================
# CLASSIFY GENERATION ERRORS
# =========================================================

def error_code(exc):

    response = getattr(
        exc,
        "response",
        None
    )

    # Extract provider HTTP status.

    for value in (

        getattr(exc, "code", None),

        getattr(exc, "status_code", None),

        getattr(response, "status_code", None)
    ):

        if str(value).isdigit():

            if str(value) == "408":
                return "504"

            return str(value)

    # Inspect exception inheritance.

    names = {
        cls.__name__
        for cls in type(exc).__mro__
    }

    # Timeout failures

    if names & {

        "TimeoutError",
        "TimeoutException",
        "ReadTimeout",
        "ConnectTimeout",
        "WriteTimeout",
        "PoolTimeout"

    }:

        return "504"

    # Temporary network failures

    if names & {

        "RemoteProtocolError",
        "ConnectError",
        "ReadError",
        "WriteError",
        "ConnectionResetError",
        "ConnectionAbortedError",
        "BrokenPipeError"

    }:

        return "503"

    # Unknown failures must not be blindly retried.

    return "error"


# =========================================================
# GEMINI REQUEST AND RETRY HANDLING
# =========================================================

def request_gemini(
    call,
    chunks,
    role,
    **kwargs
):

    global cooldown_until

    attempts.set(())

    access = AccessController()

    start = time.monotonic()

    deadline = start + RETRY_WINDOW_SECONDS

    # Match the timeout configured in AnswerGenerator.

    reserve = int(
        os.getenv(
            "GEMINI_TIMEOUT_MS",
            "12000"
        )
    ) / 1000

    status = 503

    for index in range(MAX_ATTEMPTS):

        # -------------------------------------------------
        # Verify permissions before every provider request
        # -------------------------------------------------

        if not chunks or not access.verify_chunks(
            chunks,
            role
        ):

            raise PermissionError(
                "Policy access changed."
            )

        # -------------------------------------------------
        # Check provider cooldown
        # -------------------------------------------------

        with lock:

            now = time.monotonic()

            if now < cooldown_until:

                raise TemporaryFailure(
                    chunks,
                    429
                )

        # -------------------------------------------------
        # Check remaining retry budget
        # -------------------------------------------------

        if index and now + reserve > deadline:

            raise TemporaryFailure(
                chunks,
                status
            )

        try:

            result = call(**kwargs)

        except Exception as exc:

            code = error_code(exc)

            attempts.set(
                attempts.get() + (code,)
            )

            # Permanent failures are not retried.

            if code not in {

                "429",
                "500",
                "502",
                "503",
                "504"

            }:

                raise

            if code in {"429", "504"}:

                status = int(code)

            else:

                status = 503

            # ---------------------------------------------
            # Exponential backoff and jitter
            # ---------------------------------------------

            base = (
                2.0 if status == 429
                else 0.6
            )

            delay = max(

                retry_after(exc),

                base * (2 ** index)

            ) + random.uniform(0, 0.4)

            now = time.monotonic()

            # ---------------------------------------------
            # Store rate-limit cooldown
            # ---------------------------------------------

            if status == 429:

                with lock:

                    cooldown_until = max(
                        cooldown_until,
                        now + delay
                    )

            logger.warning(

                "Gemini attempt %d/%d failed "
                "(%s, %s) after %.2fs",

                index + 1,

                MAX_ATTEMPTS,

                type(exc).__name__,

                code,

                now - start
            )

            # ---------------------------------------------
            # Stop if another complete attempt cannot fit
            # ---------------------------------------------

            if (

                index + 1 == MAX_ATTEMPTS

                or now + delay + reserve > deadline

            ):

                raise TemporaryFailure(

                    chunks,

                    status

                ) from None

            time.sleep(delay)

        else:

            attempts.set(
                attempts.get() + ("ok",)
            )

            return result


# =========================================================
# KEYWORD EXTRACTION FOR FALLBACK
# =========================================================

STOP_WORDS = set(

    "what when where which does should would "
    "could have with from about that this there "
    "company policy current procedure under "
    "please tell give explain after before "
    "into employee employees".split()
)


def terms(text):

    return set(

        re.findall(
            r"[a-z]{4,}",
            text.lower()
        )

    ) - STOP_WORDS


# =========================================================
# AUTHORIZED EVIDENCE FALLBACK
# =========================================================

def excerpts(
    question,
    chunks,
    role
):

    access = AccessController()

    if not chunks or not access.verify_chunks(
        chunks,
        role
    ):

        return None

    query = terms(question)

    selected = []

    for row in chunks:

        # Verify role permissions.

        roles = row.get("allowed_roles")

        if (

            not isinstance(
                roles,
                (list, tuple, set)
            )

            or role not in roles

        ):

            continue

        text = (
            row.get("text") or ""
        ).strip()

        if not text:
            continue

        if len(text) > MAX_EXCERPT_LENGTH:
            continue

        # Conservative relevance check.

        hits = len(
            query & terms(text)
        )

        if (

            hits < 2

            or hits * 2 < len(query)

        ):

            continue

        item = dict(row)

        # Prevent raw page context exposure.

        item.pop(
            "page_context",
            None
        )

        item["citation_id"] = (
            f"S{len(selected) + 1}"
        )

        selected.append(item)

        if len(selected) == MAX_EXCERPTS:

            break

    # Final authorization check.

    if not selected or not access.verify_chunks(
        selected,
        role
    ):

        return None

    parts = [

        "Answer generation is temporarily unavailable. "
        "These matching policy sections may be incomplete. "
        "Please check the effective dates and conditions."
    ]

    for row in selected:

        valid_from = row["valid_from"]

        valid_to = (
            row.get("valid_to")
            or "ongoing"
        )

        parts.append(

            f"{row['record_id']} "

            f"({valid_from} to {valid_to}) "

            f"[{row['citation_id']}]\n"

            + row["text"].strip()
        )

    return {

        "answer": "\n\n".join(parts),

        "sources": selected,

        "answer_method": "policy_excerpt",

        "resolution_status": "generation_unavailable"
    }