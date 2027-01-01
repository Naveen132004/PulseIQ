import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Header, Request, Response

from app.core.config import get_settings
from app.core.rate_limit import limit
from app.policy.access import Db, SignedIn
from app.schemas.accounts import (
    DeleteAccount,
    ForgotPassword,
    Login,
    Me,
    RegisterDoctor,
    RegisterHospital,
    RegisterPatient,
    ResetPassword,
    SessionOut,
    TokenResponse,
    VerifyEmail,
)
from app.services import accounts, closing, email_codes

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
    later: BackgroundTasks,
    user_agent: UserAgent = None,
) -> TokenResponse:
    limit("register", _client(request), 10, seconds=600)
    later.add_task(email_codes.send_verification, data.email)
    return _respond(response, accounts.register_patient(db, data, user_agent))


@router.post("/auth/register/doctor", status_code=201)
def register_doctor(
    data: RegisterDoctor,
    request: Request,
    response: Response,
    db: Db,
    later: BackgroundTasks,
    user_agent: UserAgent = None,
) -> TokenResponse:
    limit("register", _client(request), 10, seconds=600)
    later.add_task(email_codes.send_verification, data.email)
    return _respond(response, accounts.register_doctor(db, data, user_agent))


@router.post("/auth/register/hospital", status_code=201)
def register_hospital(
    data: RegisterHospital,
    request: Request,
    response: Response,
    db: Db,
    later: BackgroundTasks,
    user_agent: UserAgent = None,
) -> TokenResponse:
    limit("register", _client(request), 10, seconds=600)
    later.add_task(email_codes.send_verification, data.email)
    return _respond(response, accounts.register_hospital(db, data, user_agent))


@router.post("/auth/login")
def login(
    data: Login, request: Request, response: Response, db: Db, user_agent: UserAgent = None
) -> TokenResponse:
    # Per account, so many addresses can't guess one password; per address, for the reverse.
    limit("login-account", data.email.lower(), 10)
    limit("login-address", _client(request), 30)
    return _respond(response, accounts.login(db, data.email, data.password, user_agent, data.role))


@router.post("/auth/password/forgot", status_code=204)
def forgot_password(data: ForgotPassword, request: Request, later: BackgroundTasks) -> None:
    """Emails a reset code. The answer is the same whether or not the account exists."""
    limit("forgot-account", data.email.lower(), 3, seconds=900)
    limit("forgot-account-day", data.email.lower(), 10, seconds=86_400)
    limit("forgot-address", _client(request), 10, seconds=900)
    later.add_task(email_codes.send_reset, data.email)


@router.post("/auth/password/reset", status_code=204)
def reset_password(data: ResetPassword, request: Request, db: Db, later: BackgroundTasks) -> None:
    """Sets a new password with an emailed code and logs the account out everywhere."""
    limit("email-code", _client(request), 20, seconds=600)
    email = email_codes.reset_password(db, data.email, data.code, data.password)
    later.add_task(email_codes.send_password_changed, email)


@router.post("/auth/refresh")
def refresh(
    response: Response, db: Db, token: RefreshCookie = None, user_agent: UserAgent = None
) -> TokenResponse:
    if not token:
        raise accounts.SESSION_ENDED
    return _respond(response, accounts.refresh(db, token, user_agent))


@router.post("/auth/logout", status_code=204)
def logout(response: Response, db: Db, caller: SignedIn) -> None:
    accounts.end_session(db, caller.user.id, caller.session_id)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.post("/auth/logout-all", status_code=204)
def logout_all(response: Response, db: Db, caller: SignedIn) -> None:
    accounts.end_session(db, caller.user.id, action="session.all_ended")
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.get("/me")
def me(caller: SignedIn) -> Me:
    return Me.model_validate(caller.user)


@router.post("/me/email/verify", status_code=204)
def verify_email(data: VerifyEmail, db: Db, caller: SignedIn) -> None:
    """Confirms the address with the code sent to it. A new account works only after this."""
    limit("verify-email-try", str(caller.user.id), 20, seconds=600)
    email_codes.verify_email(db, caller.user, data.code)


@router.post("/me/email/verification", status_code=204)
def send_verification(caller: SignedIn, later: BackgroundTasks) -> None:
    """Emails a new confirmation code. Earlier ones stop working."""
    limit("verify-email", str(caller.user.id), 3, seconds=900)
    limit("verify-email-day", str(caller.user.id), 10, seconds=86_400)
    later.add_task(email_codes.send_verification, caller.user.email)


@router.post("/me/delete", status_code=204)
def delete_account(data: DeleteAccount, response: Response, db: Db, caller: SignedIn) -> None:
    """Deletes the account and everything it owns, after checking the password again."""
    limit("delete-account", str(caller.user.id), 5, seconds=600)
    closing.delete_account(db, caller.user, data.password)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.get("/me/sessions")
def sessions(db: Db, caller: SignedIn) -> list[SessionOut]:
    return accounts.list_sessions(db, caller.user, caller.session_id)


@router.delete("/me/sessions/{session_id}", status_code=204)
def end_session(session_id: uuid.UUID, db: Db, caller: SignedIn) -> None:
    accounts.end_session(db, caller.user.id, session_id)
