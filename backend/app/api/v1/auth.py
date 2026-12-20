import uuid
from typing import Annotated

from fastapi import APIRouter, Cookie, Header, Request, Response

from app.core.config import get_settings
from app.core.rate_limit import limit
from app.policy.access import AnyCaller, Db
from app.schemas.accounts import (
    Login,
    Me,
    RegisterDoctor,
    RegisterHospital,
    RegisterPatient,
    SessionOut,
    TokenResponse,
)
from app.services import accounts

router = APIRouter(tags=["accounts"])

COOKIE = "pulseiq_refresh"
COOKIE_PATH = "/api/v1/auth"
UserAgent = Annotated[str | None, Header()]
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE)]


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _respond(response: Response, tokens: accounts.Tokens) -> TokenResponse:
    settings = get_settings()
    response.set_cookie(
        COOKIE,
        tokens.refresh,
        max_age=settings.refresh_token_days * 86_400,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.environment == "production",
        samesite="strict",
    )
    return TokenResponse(access_token=tokens.access, expires_in=settings.access_token_minutes * 60)


@router.post("/auth/register/patient", status_code=201)
def register_patient(
    data: RegisterPatient,
    request: Request,
    response: Response,
    db: Db,
    user_agent: UserAgent = None,
) -> TokenResponse:
    limit("register", _client(request), 10, seconds=600)
    return _respond(response, accounts.register_patient(db, data, user_agent))


@router.post("/auth/register/doctor", status_code=201)
def register_doctor(
    data: RegisterDoctor,
    request: Request,
    response: Response,
    db: Db,
    user_agent: UserAgent = None,
) -> TokenResponse:
    limit("register", _client(request), 10, seconds=600)
    return _respond(response, accounts.register_doctor(db, data, user_agent))


@router.post("/auth/register/hospital", status_code=201)
def register_hospital(
    data: RegisterHospital,
    request: Request,
    response: Response,
    db: Db,
    user_agent: UserAgent = None,
) -> TokenResponse:
    limit("register", _client(request), 10, seconds=600)
    return _respond(response, accounts.register_hospital(db, data, user_agent))


@router.post("/auth/login")
def login(
    data: Login, request: Request, response: Response, db: Db, user_agent: UserAgent = None
) -> TokenResponse:
    # Per account, so many addresses can't guess one password; per address, for the reverse.
    limit("login-account", data.email.lower(), 10)
    limit("login-address", _client(request), 30)
    return _respond(response, accounts.login(db, data.email, data.password, user_agent))


@router.post("/auth/refresh")
def refresh(
    response: Response, db: Db, token: RefreshCookie = None, user_agent: UserAgent = None
) -> TokenResponse:
    if not token:
        raise accounts.SESSION_ENDED
    return _respond(response, accounts.refresh(db, token, user_agent))


@router.post("/auth/logout", status_code=204)
def logout(response: Response, db: Db, caller: AnyCaller) -> None:
    accounts.end_session(db, caller.user.id, caller.session_id)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.post("/auth/logout-all", status_code=204)
def logout_all(response: Response, db: Db, caller: AnyCaller) -> None:
    accounts.end_session(db, caller.user.id, action="session.all_ended")
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.get("/me")
def me(caller: AnyCaller) -> Me:
    return Me.model_validate(caller.user)


@router.get("/me/sessions")
def sessions(db: Db, caller: AnyCaller) -> list[SessionOut]:
    return accounts.list_sessions(db, caller.user, caller.session_id)


@router.delete("/me/sessions/{session_id}", status_code=204)
def end_session(session_id: uuid.UUID, db: Db, caller: AnyCaller) -> None:
    accounts.end_session(db, caller.user.id, session_id)
