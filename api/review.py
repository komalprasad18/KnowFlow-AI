import hmac
import json
import os
import secrets
import time

from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from fastapi import (
    APIRouter,
    HTTPException,
    Request,
    Response
)

from pydantic import (
    BaseModel,
    Field
)


# =========================================================
# ROUTER CONFIGURATION
# =========================================================

router = APIRouter(
    prefix="/review",
    tags=["Evaluation Dashboard"]
)

ROOT_DIR = Path(__file__).resolve().parents[1]

REPORT_PATH = (
    ROOT_DIR
    / "data"
    / "evaluation"
    / "dashboard.json"
)

COOKIE_NAME = "kf_review"

SESSION_DURATION = 1800

sessions = {}

session_lock = Lock()


# =========================================================
# LOGIN REQUEST
# =========================================================

class ReviewerLogin(BaseModel):

    password: str = Field(
        min_length=1,
        max_length=256
    )


# =========================================================
# REVIEWER AUTHENTICATION
# =========================================================

@router.post("/login")
def reviewer_login(
    body: ReviewerLogin,
    response: Response
):

    expected_password = os.getenv(
        "KNOWFLOW_REVIEW_PASSWORD",
        ""
    )

    if len(expected_password) < 20:

        raise HTTPException(
            status_code=503,
            detail="Reviewer access is disabled."
        )

    if not hmac.compare_digest(
        body.password.encode(),
        expected_password.encode()
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid reviewer password."
        )

    session_token = secrets.token_urlsafe(32)

    current_time = time.monotonic()

    with session_lock:

        # Remove expired sessions.

        for token in list(sessions):

            if sessions[token] <= current_time:

                sessions.pop(token)

        sessions[session_token] = (
            current_time + SESSION_DURATION
        )

    response.set_cookie(

        key=COOKIE_NAME,

        value=session_token,

        max_age=SESSION_DURATION,

        httponly=True,

        samesite="strict",

        secure=os.getenv("KF_HTTPS") == "1"
    )

    response.headers["Cache-Control"] = (
        "no-store"
    )

    return {

        "ok": True
    }


# =========================================================
# REVIEWER LOGOUT
# =========================================================

@router.post("/logout")
def reviewer_logout(
    request: Request,
    response: Response
):

    token = request.cookies.get(
        COOKIE_NAME
    )

    with session_lock:

        sessions.pop(token, None)

    response.delete_cookie(
        COOKIE_NAME
    )

    response.headers["Cache-Control"] = (
        "no-store"
    )

    return {

        "ok": True
    }


# =========================================================
# PROTECTED DASHBOARD REPORT
# =========================================================

@router.get("/report")
def evaluation_report(
    request: Request,
    response: Response
):

    token = request.cookies.get(
        COOKIE_NAME
    )

    with session_lock:

        expiry = sessions.get(
            token,
            0
        )

    if expiry <= time.monotonic():

        raise HTTPException(
            status_code=401,
            detail="Reviewer sign-in required."
        )

    try:

        with REPORT_PATH.open(
            encoding="utf-8-sig"
        ) as file:

            modified_time = os.fstat(
                file.fileno()
            ).st_mtime

            data = json.load(file)

        if (
            not isinstance(data, dict)

            or data.get("format") != "knowflow-1"
        ):

            raise ValueError(
                "Invalid report format."
            )

        if (

            not isinstance(
                data.get("retrieval"),
                list
            )

            or not isinstance(
                data.get("quality"),
                list
            )

            or not isinstance(
                data.get("security"),
                dict
            )
        ):

            raise ValueError(
                "Invalid report structure."
            )

    except FileNotFoundError:

        raise HTTPException(

            status_code=404,

            detail=(
                "Evaluation report not found. "
                "Generate it using python -m scripts.dashboard"
            )

        ) from None

    except (OSError, ValueError):

        raise HTTPException(

            status_code=503,

            detail=(
                "Unable to read evaluation report. "
                "Regenerate the report and refresh."
            )

        ) from None

    response.headers["Cache-Control"] = (
        "private, no-store"
    )

    return {

        "report": data,

        "updated": datetime.fromtimestamp(

            modified_time,

            timezone.utc

        ).isoformat(),

        "ttl": max(

            0,

            int(expiry - time.monotonic())
        )
    }