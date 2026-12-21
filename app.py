from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel
from typing import List, Optional
from arduino_bridge import ArduinoBridge
from liquid_tracker import LiquidTracker
from object_detector import ObjectDetector
from color_detector import ColorDetector
from emotion_detector import EmotionDetector
from auth_db import (
    init_auth_db,
    register_user,
    verify_user,
    get_user_by_id,
    get_or_create_google_user,
    get_user_phone_e164,
    is_user_admin,
    list_users_admin,
    admin_update_user,
    _normalize_phone,
)
from auth_audit import (
    init_auth_audit_db,
    log_auth_event,
    upsert_user_session,
    list_auth_events,
    list_user_sessions,
    is_session_revoked,
    revoke_session_by_id,
    revoke_all_sessions_for_user,
)
from user_prefs import (
    init_user_prefs_db,
    get_profile,
    update_profile,
    change_password,
    get_aroma_map,
    set_aroma_label,
    list_scenario_templates,
    save_scenario_template,
    delete_scenario_template,
)
import asyncio
import threading
import time
import random
import secrets
import os
import json
import urllib.parse
import urllib.request
import urllib.error
import base64
from dotenv import load_dotenv

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_BASE_DIR, ".env"))

SESSION_SECRET = os.environ.get("SESSION_SECRET_KEY", "").strip()
if not SESSION_SECRET:
    # Без SESSION_SECRET_KEY в .env: случаен ключ при всеки старт (сесиите не оцеляват
    # рестарт, но никой не може да подправи login бисквитка с ключ от кода).
    SESSION_SECRET = secrets.token_urlsafe(48)
    print("[SYNAPSE] WARNING: SESSION_SECRET_KEY липсва в .env — използвам временен ключ")


def _env_flag(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


# Показване на 2FA кода на екрана, когато SMS не може да се изпрати.
# Удобно, докато Twilio не работи, но позволява вход само с парола — изключете го
# (SYNAPSE_2FA_SHOW_CODE=false), когато SMS-ите работят.
SHOW_2FA_CODE_FALLBACK = _env_flag("SYNAPSE_2FA_SHOW_CODE", False)

# ── Защита от brute-force при вход ──
LOGIN_WINDOW_SECONDS = 15 * 60
MAX_FAILS_PER_ACCOUNT = 5
MAX_FAILS_PER_IP = 20
MAX_2FA_ATTEMPTS = 5
_login_failures: dict[str, list[float]] = {}
_login_failures_lock = threading.Lock()


def _login_block_seconds(ip: str, identifier: str) -> int:
    """Колко секунди остават до нов опит (0 = може)."""
    now = time.time()
    wait = 0
    with _login_failures_lock:
        for key, limit in ((f"ip:{ip}", MAX_FAILS_PER_IP), (f"id:{identifier.strip().lower()}", MAX_FAILS_PER_ACCOUNT)):
            fails = [t for t in _login_failures.get(key, []) if now - t < LOGIN_WINDOW_SECONDS]
            _login_failures[key] = fails
            if len(fails) >= limit:
                wait = max(wait, int(fails[0] + LOGIN_WINDOW_SECONDS - now) + 1)
    return wait


def _record_login_failure(ip: str, identifier: str) -> None:
    now = time.time()
    with _login_failures_lock:
        for key in (f"ip:{ip}", f"id:{identifier.strip().lower()}"):
            _login_failures.setdefault(key, []).append(now)


def _clear_login_failures(identifier: str) -> None:
    with _login_failures_lock:
        _login_failures.pop(f"id:{identifier.strip().lower()}", None)
PUBLIC_URL = os.environ.get("PUBLIC_URL", "https://diplomaproject.synapse-direct.net").rstrip("/")
OG_IMAGE = f"{PUBLIC_URL}/static/og-preview.jpg"
OG_DESCRIPTION = "S.Y.N.A.P.S.E — интелигентна ароматна система с AI режими и управление на разпрашители."


def _inject_share_meta(html: str, title: str = "S.Y.N.A.P.S.E") -> str:
    if "og:image" in html:
        return html
    meta = f"""
  <meta name="description" content="{OG_DESCRIPTION}">
  <meta name="theme-color" content="#0a0a14">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="S.Y.N.A.P.S.E">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{OG_DESCRIPTION}">
  <meta property="og:url" content="{PUBLIC_URL}/">
  <meta property="og:image" content="{OG_IMAGE}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:locale" content="bg_BG">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title}">
  <meta name="twitter:description" content="{OG_DESCRIPTION}">
  <meta name="twitter:image" content="{OG_IMAGE}">
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>⚡</text></svg>">
"""
    return html.replace("</head>", meta + "</head>", 1)


def _read_html(path: str, title: str = "S.Y.N.A.P.S.E") -> str:
    with open(path, "r", encoding="utf-8") as f:
        return _inject_share_meta(f.read(), title=title)

app = FastAPI()
init_auth_db()
init_auth_audit_db()
init_user_prefs_db()

bridge = ArduinoBridge()
bridge.connect()

tracker = LiquidTracker()
command_lock = threading.Lock()
diffuser_states = {i: False for i in range(1, 10)}


def _on_object_command(device_id: int):
    with command_lock:
        response = bridge.send_command(device_id)
        time.sleep(0.3)
    is_now_on = _apply_toggle_state(device_id, response)
    if device_id <= 8:
        if is_now_on:
            tracker.on_activated(device_id)
        else:
            tracker.on_deactivated(device_id)


def _on_color_command(device_id: int):
    with command_lock:
        response = bridge.send_command(device_id)
        time.sleep(0.3)
    is_now_on = _apply_toggle_state(device_id, response)
    if device_id <= 8:
        if is_now_on:
            tracker.on_activated(device_id)
        else:
            tracker.on_deactivated(device_id)


object_detector = ObjectDetector(on_command=_on_object_command)
color_detector  = ColorDetector(on_command=_on_color_command)
emotion_detector = EmotionDetector(on_command=_on_color_command)

# Камерата е една → само един камерен режим може да работи наведнъж.
_CAMERA_MODES = {"object": object_detector, "color": color_detector, "emotion": emotion_detector}
_camera_mode_lock = threading.Lock()


def _mode_is_running(detector) -> bool:
    return bool(detector._running or (detector._thread is not None and detector._thread.is_alive()))


def _start_camera_mode(name: str) -> None:
    """Спира другите камерни режими (и гаси техните дифузери), после стартира избрания."""
    with _camera_mode_lock:
        stopped_any = False
        for other, detector in _CAMERA_MODES.items():
            if other != name and _mode_is_running(detector):
                detector.stop()
                stopped_any = True
        if stopped_any:
            time.sleep(1.0)  # драйверът на камерата има нужда от миг да я освободи
        _CAMERA_MODES[name].start()


def _stop_camera_mode(name: str) -> None:
    with _camera_mode_lock:
        _CAMERA_MODES[name].stop()


if os.environ.get("SYNAPSE_PRELOAD_MODELS", "1").strip() != "0":
    # Зареждаме YOLO във фонов режим, за да е готов при първото „Стартирай“.
    threading.Thread(target=object_detector.preload, daemon=True).start()


def _send_diffuser_command(number: int):
    with command_lock:
        return bridge.send_command(number)


def _command_failed(response: str) -> bool:
    if not response:
        return True
    if response in ("Няма връзка", "Няма отговор"):
        return True
    if "BUSY" in response.upper():
        return True
    return False


def _apply_toggle_state(device_id: int, response: str) -> bool:
    """Arduino toggle: при успешна команда обръщаме проследяваното състояние."""
    if _command_failed(response):
        return diffuser_states[device_id]
    upper = response.upper()
    if " OFF" in upper or upper.endswith("OFF"):
        diffuser_states[device_id] = False
    elif " ON" in upper or upper.endswith("ON") or "ON " in upper:
        diffuser_states[device_id] = True
    else:
        diffuser_states[device_id] = not diffuser_states[device_id]
    return diffuser_states[device_id]


def _is_public_path(path: str) -> bool:
    if path.startswith("/static"):
        return True
    return path in {
        "/login",
        "/register",
        "/api/auth/captcha",
        "/api/auth/login",
        "/api/auth/login/verify-2fa",
        "/api/auth/register",
        "/api/auth/google/start",
        "/api/auth/google/callback",
    }


def _is_link_preview_bot(user_agent: str) -> bool:
    ua = user_agent.lower()
    bots = (
        "facebookexternalhit",
        "twitterbot",
        "linkedinbot",
        "whatsapp",
        "telegrambot",
        "slackbot",
        "discordbot",
        "applebot",
        "googlebot",
        "bingbot",
    )
    return any(bot in ua for bot in bots)


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    path = request.url.path
    if _is_public_path(path):
        return await call_next(request)

    if path == "/" and _is_link_preview_bot(request.headers.get("user-agent", "")):
        return await call_next(request)

    if "session" not in request.scope:
        return await call_next(request)
    user = request.session.get("user")
    if user:
        sk = request.session.get("session_id")
        if sk and is_session_revoked(sk):
            request.session.clear()
            if path.startswith("/api/"):
                return JSONResponse({"error": "Сесията е прекратена от admin"}, status_code=401)
            return RedirectResponse(url="/login?error=session_revoked", status_code=302)
        uid = request.session.get("user_id")
        if uid and sk:
            ip = request.client.host if request.client else ""
            ua = request.headers.get("user-agent", "")
            upsert_user_session(int(uid), sk, ip=ip, user_agent=ua)
        return await call_next(request)

    if path.startswith("/api/"):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    return RedirectResponse(url="/login", status_code=302)


class AuthRequest(BaseModel):
    identifier: str
    password: str


class RegisterRequest(BaseModel):
    full_name: str
    username: str
    email: str = ""
    phone: str = ""
    password: str
    captcha_id: str
    captcha_answer: str


class LoginRequest(BaseModel):
    identifier: str
    password: str
    captcha_id: str
    captcha_answer: str


class TwoFAVerifyRequest(BaseModel):
    code: str


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    bio: Optional[str] = None
    gender: Optional[str] = None
    hobbies: Optional[List[str]] = None


class ChangePasswordRequest(BaseModel):
    current_password: str = ""
    new_password: str


class AromaLabelRequest(BaseModel):
    diffuser_id: int
    custom_name: str = ""


class ScenarioTemplateRequest(BaseModel):
    name: str
    steps: List[dict]


class AdminUserPatchRequest(BaseModel):
    is_admin: Optional[bool] = None
    twofa_enabled: Optional[bool] = None


def _session_user_id(request: Request) -> Optional[int]:
    uid = request.session.get("user_id")
    return int(uid) if uid else None


def _new_captcha():
    a = random.randint(1, 9)
    b = random.randint(1, 9)
    captcha_id = secrets.token_urlsafe(12)
    answer = str(a + b)
    return {"captcha_id": captcha_id, "question": f"{a} + {b} = ?", "answer": answer}


def _client_meta(request: Request) -> tuple[str, str]:
    ip = request.client.host if request.client else ""
    ua = request.headers.get("user-agent", "")
    return ip, ua


def _set_user_session(request: Request, user: dict):
    if not user:
        return
    request.session["user"] = user["username"]
    request.session["user_id"] = user["id"]
    request.session["user_name"] = user.get("full_name") or user["username"]
    sk = request.session.get("session_id")
    if not sk:
        sk = secrets.token_urlsafe(16)
        request.session["session_id"] = sk
    ip, ua = _client_meta(request)
    upsert_user_session(user["id"], sk, ip=ip, user_agent=ua)


def _require_admin(request: Request) -> Optional[int]:
    uid = _session_user_id(request)
    if not uid or not is_user_admin(uid):
        return None
    return uid


def _google_redirect_uri(request: Request) -> str:
    """Redirect URI трябва да съвпада с хоста (localhost vs 127.0.0.1 vs IP)."""
    base = str(request.base_url).rstrip("/")
    return f"{base}/api/auth/google/callback"


def _twilio_send_sms(to_phone: str, body: str) -> tuple[bool, str]:
    """
    Изпраща SMS през Twilio REST API без доп. зависимости.
    Изисква env:
      - TWILIO_ACCOUNT_SID
      - TWILIO_AUTH_TOKEN
      - TWILIO_FROM_NUMBER
    """
    sid = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
    token = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
    from_number = os.environ.get("TWILIO_FROM_NUMBER", "").strip()
    if not sid or not token or not from_number:
        return False, "twilio_not_configured"

    to_e164 = _normalize_phone(to_phone)
    if not to_e164 or not to_e164.startswith("+"):
        return False, "invalid_phone"

    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    payload = urllib.parse.urlencode(
        {"To": to_e164, "From": from_number, "Body": body}
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    basic = base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii")
    req.add_header("Authorization", f"Basic {basic}")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return True, data.get("sid", "ok")
    except urllib.error.HTTPError as e:
        err_raw = e.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(err_raw)
            return False, f"twilio_{err_json.get('code', e.code)}:{err_json.get('message', err_raw)[:200]}"
        except json.JSONDecodeError:
            return False, f"twilio_http_{e.code}:{err_raw[:200]}"
    except urllib.error.URLError as e:
        return False, f"network:{getattr(e, 'reason', e)}"
    except Exception as e:
        return False, f"twilio_error:{type(e).__name__}"


@app.get("/api/auth/captcha")
async def auth_captcha(request: Request):
    c = _new_captcha()
    request.session[f"captcha:{c['captcha_id']}"] = c["answer"]
    return {"captcha_id": c["captcha_id"], "question": c["question"]}


def _validate_captcha(request: Request, captcha_id: str, answer: str) -> bool:
    key = f"captcha:{captcha_id}"
    expected = request.session.get(key)
    if expected is None:
        return False
    request.session.pop(key, None)  # one-time
    return str(answer).strip() == str(expected).strip()


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if request.session.get("user"):
        return RedirectResponse(url="/", status_code=302)
    return _read_html("static/login.html", title="S.Y.N.A.P.S.E — Вход")


@app.get("/register", response_class=HTMLResponse)
def register_page():
    return _read_html("static/register.html", title="S.Y.N.A.P.S.E — Регистрация")


@app.post("/api/auth/register")
async def auth_register(payload: RegisterRequest, request: Request):
    if not _validate_captcha(request, payload.captcha_id, payload.captcha_answer):
        return JSONResponse({"ok": False, "error": "Невалидна CAPTCHA"}, status_code=400)

    ok, message = register_user(
        username=payload.username,
        password=payload.password,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
    )
    if not ok:
        return JSONResponse({"ok": False, "error": message}, status_code=400)
    return {"ok": True}


@app.post("/api/auth/login")
async def auth_login(payload: LoginRequest, request: Request):
    if not _validate_captcha(request, payload.captcha_id, payload.captcha_answer):
        return JSONResponse({"ok": False, "error": "Невалидна CAPTCHA"}, status_code=400)

    ip, ua = _client_meta(request)
    wait = _login_block_seconds(ip, payload.identifier)
    if wait:
        log_auth_event("login_blocked", ip=ip, user_agent=ua, details={"identifier": payload.identifier[:64]})
        minutes = max(1, (wait + 59) // 60)
        return JSONResponse(
            {"ok": False, "error": f"Твърде много неуспешни опити. Опитайте отново след {minutes} мин."},
            status_code=429,
        )

    user = verify_user(payload.identifier, payload.password)
    if not user:
        _record_login_failure(ip, payload.identifier)
        log_auth_event("login_failed", ip=ip, user_agent=ua, details={"identifier": payload.identifier[:64]})
        return JSONResponse({"ok": False, "error": "Невалидни данни за вход"}, status_code=401)
    _clear_login_failures(payload.identifier)

    if user.get("twofa_enabled"):
        # basic per-session throttling
        last_sent = int(request.session.get("pending_2fa_last_sent", 0) or 0)
        now_ts = int(time.time())
        if now_ts - last_sent < 20:
            return JSONResponse({"ok": False, "error": "Моля изчакайте 20 секунди преди нов код"}, status_code=429)

        code = f"{random.randint(100000, 999999)}"
        request.session["pending_2fa_user_id"] = user["id"]
        request.session["pending_2fa_code"] = code
        request.session["pending_2fa_expires"] = int(time.time()) + 300
        request.session["pending_2fa_last_sent"] = now_ts
        request.session["pending_2fa_attempts"] = 0

        phone = get_user_phone_e164(user["id"])
        delivered = False
        channel = "dev_log"
        sms_error = ""
        if phone:
            if request.cookies.get("synapse_lang", "en") == "bg":
                sms_text = f"S.Y.N.A.P.S.E 2FA код: {code} (валиден 5 мин.)"
            else:
                sms_text = f"S.Y.N.A.P.S.E 2FA code: {code} (valid for 5 min)"
            ok, msg = _twilio_send_sms(phone, sms_text)
            if ok:
                delivered = True
                channel = "sms"
            else:
                sms_error = msg
                print(f"[SYNAPSE 2FA] twilio_failed={msg} user={user['username']} phone={phone}")

        if not delivered:
            print(f"[SYNAPSE 2FA] user={user['username']} phone={phone or 'none'} code={code}")

        log_auth_event(
            "twofa_sent",
            user_id=user["id"],
            ip=ip,
            user_agent=ua,
            details={
                "channel": channel,
                "phone": phone[:6] + "***" if phone else None,
                "sms_error": sms_error or None,
            },
        )

        hint = "Въведете 2FA кода от SMS."
        if channel == "sms":
            hint = "Кодът е изпратен по SMS на регистрирания телефон."
        elif not phone:
            hint = "Няма телефон в профила — вижте кода по-долу."
        elif "21608" in sms_error or "unverified" in sms_error.lower():
            hint = (
                "SMS не може да се изпрати (Twilio Trial — номерът не е верифициран). "
                "Използвайте кода по-долу."
            )
        elif sms_error:
            hint = "SMS не се изпрати — използвайте кода по-долу."

        resp = {
            "ok": True,
            "twofa_required": True,
            "channel": channel,
            "message": hint,
            "sms_error": sms_error or None,
        }
        if not delivered:
            if not SHOW_2FA_CODE_FALLBACK:
                for k in ("pending_2fa_user_id", "pending_2fa_code", "pending_2fa_expires"):
                    request.session.pop(k, None)
                return JSONResponse(
                    {"ok": False, "error": "2FA кодът не можа да бъде изпратен по SMS. Свържете се с администратор."},
                    status_code=503,
                )
            resp["show_code"] = True
            resp["dev_code"] = code
        return resp

    _set_user_session(request, user)
    log_auth_event("login_ok", user_id=user["id"], ip=ip, user_agent=ua)
    return {"ok": True, "username": request.session["user"], "full_name": request.session["user_name"]}


@app.post("/api/auth/login/verify-2fa")
async def auth_login_verify_2fa(payload: TwoFAVerifyRequest, request: Request):
    user_id = request.session.get("pending_2fa_user_id")
    code = request.session.get("pending_2fa_code")
    exp = request.session.get("pending_2fa_expires", 0)
    if not user_id or not code:
        return JSONResponse({"ok": False, "error": "Няма активна 2FA сесия"}, status_code=400)
    if int(time.time()) > int(exp):
        return JSONResponse({"ok": False, "error": "2FA кодът е изтекъл"}, status_code=400)
    ip, ua = _client_meta(request)
    if not secrets.compare_digest(str(payload.code).strip(), str(code).strip()):
        attempts = int(request.session.get("pending_2fa_attempts", 0) or 0) + 1
        request.session["pending_2fa_attempts"] = attempts
        log_auth_event("twofa_failed", user_id=int(user_id), ip=ip, user_agent=ua)
        if attempts >= MAX_2FA_ATTEMPTS:
            for k in ("pending_2fa_user_id", "pending_2fa_code", "pending_2fa_expires", "pending_2fa_attempts"):
                request.session.pop(k, None)
            return JSONResponse({"ok": False, "error": "Твърде много грешни кодове. Влезте отново."}, status_code=429)
        return JSONResponse({"ok": False, "error": "Невалиден 2FA код"}, status_code=401)

    user = get_user_by_id(int(user_id))
    if not user:
        return JSONResponse({"ok": False, "error": "Потребителят не е намерен"}, status_code=404)

    request.session.pop("pending_2fa_user_id", None)
    request.session.pop("pending_2fa_code", None)
    request.session.pop("pending_2fa_expires", None)
    request.session.pop("pending_2fa_attempts", None)
    _set_user_session(request, user)
    log_auth_event("login_ok", user_id=user["id"], ip=ip, user_agent=ua, details={"via": "2fa"})
    return {"ok": True, "username": request.session["user"], "full_name": request.session["user_name"]}


@app.post("/api/auth/logout")
async def auth_logout(request: Request):
    request.session.clear()
    return {"ok": True}


@app.get("/api/auth/me")
async def auth_me(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return JSONResponse({"ok": False}, status_code=401)
    user = get_user_by_id(int(user_id))
    if not user:
        return JSONResponse({"ok": False}, status_code=401)
    return {
        "ok": True,
        "username": user["username"],
        "full_name": user.get("full_name"),
        "email": user.get("email"),
        "phone": user.get("phone"),
        "is_admin": user.get("is_admin", False),
    }


@app.get("/api/auth/google/start")
async def auth_google_start(request: Request):
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    redirect_uri = _google_redirect_uri(request)
    if not client_id:
        return JSONResponse({"ok": False, "error": "Липсва GOOGLE_CLIENT_ID"}, status_code=400)

    state = secrets.token_urlsafe(16)
    request.session["google_oauth_state"] = state
    request.session["google_redirect_uri"] = redirect_uri
    query = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "access_type": "online",
            "prompt": "select_account",
        }
    )
    url = f"https://accounts.google.com/o/oauth2/v2/auth?{query}"
    return {"ok": True, "url": url}


@app.get("/api/auth/google/callback")
async def auth_google_callback(request: Request, code: str = "", state: str = ""):
    if not code:
        return RedirectResponse(url="/login?error=google_missing_code", status_code=302)
    expected_state = request.session.get("google_oauth_state")
    if not expected_state or state != expected_state:
        return RedirectResponse(url="/login?error=google_invalid_state", status_code=302)
    # one-time
    request.session.pop("google_oauth_state", None)

    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    redirect_uri = request.session.get("google_redirect_uri") or _google_redirect_uri(request)
    if not client_id or not client_secret:
        return RedirectResponse(url="/login?error=google_not_configured", status_code=302)

    try:
        token_payload = urllib.parse.urlencode(
            {
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            }
        ).encode("utf-8")
        token_req = urllib.request.Request(
            "https://oauth2.googleapis.com/token",
            data=token_payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(token_req, timeout=10) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))
        access_token = token_data.get("access_token")
        if not access_token:
            return RedirectResponse(url="/login?error=google_no_access_token", status_code=302)

        profile_req = urllib.request.Request(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        with urllib.request.urlopen(profile_req, timeout=10) as resp:
            profile = json.loads(resp.read().decode("utf-8"))

        google_sub = profile.get("sub")
        email = profile.get("email", "")
        full_name = profile.get("name", "")
        if not google_sub or not email:
            return RedirectResponse(url="/login?error=google_profile_incomplete", status_code=302)

        user = get_or_create_google_user(google_sub=google_sub, email=email, full_name=full_name)
        if not user:
            return RedirectResponse(url="/login?error=google_user_create_failed", status_code=302)
        _set_user_session(request, user)
        request.session.pop("google_redirect_uri", None)
        base = str(request.base_url).rstrip("/")
        return RedirectResponse(url=f"{base}/", status_code=302)
    except Exception as e:
        print(f"[SYNAPSE] Google OAuth error: {e}")
        return RedirectResponse(url="/login?error=google_oauth_failed", status_code=302)


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request):
    if not _require_admin(request):
        return RedirectResponse(url="/login", status_code=302)
    return _read_html("static/admin.html", title="S.Y.N.A.P.S.E — Админ")


@app.get("/api/admin/overview")
async def api_admin_overview(request: Request):
    admin_id = _require_admin(request)
    if not admin_id:
        return JSONResponse({"ok": False, "error": "Forbidden"}, status_code=403)
    my_sk = request.session.get("session_id")
    sessions = list_user_sessions(50)
    for s in sessions:
        s["is_current"] = bool(my_sk and s.get("session_key") == my_sk)
        s.pop("session_key", None)
    return {
        "ok": True,
        "current_user_id": admin_id,
        "users": list_users_admin(),
        "events": list_auth_events(100),
        "sessions": sessions,
        "diffusers": [
            {
                "device_id": i,
                "on": diffuser_states.get(i, False),
                "level": tracker.get_levels().get(i),
            }
            for i in range(1, 10)
        ],
        "arduino_connected": bridge.connected,
        "twilio_configured": bool(
            os.environ.get("TWILIO_ACCOUNT_SID")
            and os.environ.get("TWILIO_AUTH_TOKEN")
            and os.environ.get("TWILIO_FROM_NUMBER")
        ),
    }


@app.patch("/api/admin/users/{user_id}")
async def api_admin_patch_user(user_id: int, payload: AdminUserPatchRequest, request: Request):
    admin_id = _require_admin(request)
    if not admin_id:
        return JSONResponse({"ok": False, "error": "Forbidden"}, status_code=403)

    ok, msg = admin_update_user(
        user_id,
        admin_id,
        is_admin=payload.is_admin,
        twofa_enabled=payload.twofa_enabled,
    )
    if not ok:
        return JSONResponse({"ok": False, "error": msg}, status_code=400)

    ip, ua = _client_meta(request)
    target = get_user_by_id(user_id)
    log_auth_event(
        "admin_user_update",
        user_id=user_id,
        ip=ip,
        user_agent=ua,
        details={
            "by_admin_id": admin_id,
            "username": target["username"] if target else None,
            "is_admin": payload.is_admin,
            "twofa_enabled": payload.twofa_enabled,
        },
    )
    return {"ok": True, "user": get_user_by_id(user_id)}


@app.post("/api/admin/sessions/{session_id}/revoke")
async def api_admin_revoke_session(session_id: int, request: Request):
    admin_id = _require_admin(request)
    if not admin_id:
        return JSONResponse({"ok": False, "error": "Forbidden"}, status_code=403)

    my_sk = request.session.get("session_id")
    ok, msg, sk = revoke_session_by_id(session_id)
    if not ok:
        return JSONResponse({"ok": False, "error": msg}, status_code=404)
    if sk and sk == my_sk:
        return JSONResponse({"ok": False, "error": "Не може да прекратите собствената си сесия оттук"}, status_code=400)

    ip, ua = _client_meta(request)
    log_auth_event(
        "admin_session_revoke",
        user_id=admin_id,
        ip=ip,
        user_agent=ua,
        details={"session_row_id": session_id},
    )
    return {"ok": True}


@app.post("/api/admin/users/{user_id}/kick-sessions")
async def api_admin_kick_user_sessions(user_id: int, request: Request):
    admin_id = _require_admin(request)
    if not admin_id:
        return JSONResponse({"ok": False, "error": "Forbidden"}, status_code=403)

    if user_id == admin_id:
        return JSONResponse(
            {"ok": False, "error": "Използвайте „Изгонить сесия“ за отделни сесии (не всички ваши)."},
            status_code=400,
        )

    my_sk = request.session.get("session_id")
    count = revoke_all_sessions_for_user(user_id, except_session_key=my_sk)
    ip, ua = _client_meta(request)
    target = get_user_by_id(user_id)
    log_auth_event(
        "admin_kick_user",
        user_id=admin_id,
        ip=ip,
        user_agent=ua,
        details={"target_user_id": user_id, "username": target["username"] if target else None, "revoked": count},
    )
    return {"ok": True, "revoked": count}


@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request):
    if not _session_user_id(request):
        return RedirectResponse(url="/login", status_code=302)
    with open("static/profile.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/profile")
async def api_get_profile(request: Request):
    uid = _session_user_id(request)
    if not uid:
        return JSONResponse({"ok": False}, status_code=401)
    p = get_profile(uid)
    if not p:
        return JSONResponse({"ok": False}, status_code=404)
    return {"ok": True, "profile": p}


@app.patch("/api/profile")
async def api_update_profile(payload: ProfileUpdateRequest, request: Request):
    uid = _session_user_id(request)
    if not uid:
        return JSONResponse({"ok": False}, status_code=401)
    ok, msg = update_profile(
        uid,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        bio=payload.bio,
        gender=payload.gender,
        hobbies=payload.hobbies,
    )
    if not ok:
        return JSONResponse({"ok": False, "error": msg}, status_code=400)
    p = get_profile(uid)
    if p and payload.full_name:
        request.session["user_name"] = payload.full_name.strip()
    return {"ok": True, "profile": p}


@app.post("/api/profile/password")
async def api_change_password(payload: ChangePasswordRequest, request: Request):
    uid = _session_user_id(request)
    if not uid:
        return JSONResponse({"ok": False}, status_code=401)
    p = get_profile(uid)
    allow_google = bool(p and p.get("has_google") and not payload.current_password)
    ok, msg = change_password(uid, payload.current_password, payload.new_password, allow_google_set=allow_google)
    if not ok:
        return JSONResponse({"ok": False, "error": msg}, status_code=400)
    return {"ok": True}


@app.get("/api/user/aromas")
async def api_get_aromas(request: Request):
    uid = _session_user_id(request)
    if not uid:
        return JSONResponse({"ok": False}, status_code=401)
    aromas = get_aroma_map(uid)
    return {"ok": True, "aromas": {str(k): v for k, v in aromas.items()}}


@app.put("/api/user/aromas")
async def api_set_aroma(payload: AromaLabelRequest, request: Request):
    uid = _session_user_id(request)
    if not uid:
        return JSONResponse({"ok": False}, status_code=401)
    ok, msg = set_aroma_label(uid, payload.diffuser_id, payload.custom_name)
    if not ok:
        return JSONResponse({"ok": False, "error": msg}, status_code=400)
    aromas = get_aroma_map(uid)
    return {"ok": True, "aromas": {str(k): v for k, v in aromas.items()}}


@app.get("/api/scenario/templates")
async def api_list_templates(request: Request):
    uid = _session_user_id(request)
    if not uid:
        return JSONResponse({"ok": False}, status_code=401)
    return {"ok": True, "templates": list_scenario_templates(uid)}


@app.post("/api/scenario/templates")
async def api_save_template(payload: ScenarioTemplateRequest, request: Request):
    uid = _session_user_id(request)
    if not uid:
        return JSONResponse({"ok": False}, status_code=401)
    ok, msg, tid = save_scenario_template(uid, payload.name, payload.steps)
    if not ok:
        return JSONResponse({"ok": False, "error": msg}, status_code=400)
    return {"ok": True, "id": tid}


@app.delete("/api/scenario/templates/{template_id}")
async def api_delete_template(template_id: int, request: Request):
    uid = _session_user_id(request)
    if not uid:
        return JSONResponse({"ok": False}, status_code=401)
    if not delete_scenario_template(uid, template_id):
        return JSONResponse({"ok": False, "error": "Шаблонът не е намерен"}, status_code=404)
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def home():
    return _read_html("static/index.html", title="S.Y.N.A.P.S.E — Интелигентна ароматна система")

@app.get("/manual", response_class=HTMLResponse)
def manual_mode():
    with open("static/manual.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/queue", response_class=HTMLResponse)
def queue_mode():
    with open("static/queue.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/color", response_class=HTMLResponse)
def color_mode():
    with open("static/color.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/object", response_class=HTMLResponse)
def object_mode():
    with open("static/object.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/emotion", response_class=HTMLResponse)
def emotion_mode():
    with open("static/emotion.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/diffuser/states")
def get_diffuser_states():
    return {"states": {str(i): bool(diffuser_states[i]) for i in range(1, 10)}}


@app.post("/api/diffuser/{number}")
async def toggle_diffuser(number: int):
    if number < 1 or number > 9:
        return {"error": "Невалиден номер"}
    if number <= 8 and not diffuser_states[number]:
        can_activate, message = tracker.can_activate(number)
        if not can_activate:
            return {"error": message, "blocked": True, "is_on": False}
    was_on = diffuser_states[number]
    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(None, _send_diffuser_command, number)
    if _command_failed(response):
        return {
            "number": number,
            "response": response,
            "is_on": was_on,
            "error": response,
        }
    is_now_on = _apply_toggle_state(number, response)
    if number <= 8:
        if is_now_on:
            tracker.on_activated(number)
        else:
            tracker.on_deactivated(number)
    return {"number": number, "response": response, "is_on": is_now_on}


@app.get("/api/levels")
def get_levels():
    return tracker.get_levels()


class ResetRequest(BaseModel):
    diffuser_ids: List[int]

@app.post("/api/reset")
def reset_diffusers(request: ResetRequest):
    tracker.reset(request.diffuser_ids)
    return {"reset": request.diffuser_ids, "levels": tracker.get_levels()}

@app.post("/api/reset-all")
def reset_all():
    tracker.reset_all()
    return {"reset_all": True, "levels": tracker.get_levels()}


@app.post("/api/object/start")
async def object_start():
    await asyncio.get_running_loop().run_in_executor(None, _start_camera_mode, "object")
    return {"status": "started"}

@app.post("/api/object/stop")
async def object_stop():
    await asyncio.get_running_loop().run_in_executor(None, _stop_camera_mode, "object")
    return {"status": "stopped"}

@app.get("/api/object/status")
async def object_status():
    return object_detector.get_status()

@app.get("/api/object/frame")
async def object_frame():
    jpg = object_detector.current_frame_jpg
    if jpg is None:
        return Response(status_code=204)
    return Response(content=jpg, media_type="image/jpeg")


@app.post("/api/color/start")
async def color_start():
    await asyncio.get_running_loop().run_in_executor(None, _start_camera_mode, "color")
    return {"status": "started"}

@app.post("/api/color/stop")
async def color_stop():
    await asyncio.get_running_loop().run_in_executor(None, _stop_camera_mode, "color")
    return {"status": "stopped"}

@app.get("/api/color/status")
async def color_status():
    return color_detector.get_status()

@app.get("/api/color/frame")
async def color_frame():
    jpg = color_detector.current_frame_jpg
    if jpg is None:
        return Response(status_code=204)
    return Response(content=jpg, media_type="image/jpeg")

@app.post("/api/emotion/start")
async def emotion_start():
    await asyncio.get_running_loop().run_in_executor(None, _start_camera_mode, "emotion")
    return {"status": "started"}

@app.post("/api/emotion/stop")
async def emotion_stop():
    await asyncio.get_running_loop().run_in_executor(None, _stop_camera_mode, "emotion")
    return {"status": "stopped"}

@app.get("/api/emotion/status")
async def emotion_status():
    return emotion_detector.get_status()

@app.get("/api/emotion/frame")
async def emotion_frame():
    jpg = emotion_detector.current_frame_jpg
    if jpg is None:
        return Response(status_code=204)
    return Response(content=jpg, media_type="image/jpeg")


# SessionMiddleware ТРЯБВА да е последен (най-външен), иначе login сесията не се пази
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    same_site="lax",
    https_only=False,
)

app.mount("/static", StaticFiles(directory="static"), name="static")
