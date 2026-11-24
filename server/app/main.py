"""Smart cookie dry box: FastAPI web app (dashboard + JSON API)."""
import logging
from contextlib import asynccontextmanager
from datetime import timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from . import auth, config, mqtt_client
from .db import Device, Event, Reading, SessionLocal, User, init_db, utcnow

logging.basicConfig(level=logging.INFO)
BASE_DIR = Path(__file__).parent


def iso(dt):
    """SQLite drops the timezone; everything is stored in UTC, so put it back."""
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    mqtt_client.start()
    yield
    mqtt_client.stop()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    SessionMiddleware,
    secret_key=config.SESSION_SECRET,
    session_cookie="drybox_session",
    max_age=60 * 60 * 8,
    same_site="strict",
    https_only=config.COOKIE_SECURE,
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; "
        "style-src 'self' https://cdn.jsdelivr.net; img-src 'self' data:"
    )
    return response


@app.get("/", include_in_schema=False)
def index(request: Request):
    target = "/dashboard" if request.session.get("user_id") else "/login"
    return RedirectResponse(target, status_code=303)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {"error": None})


@app.post("/login", response_class=HTMLResponse)
def login(request: Request, username: str = Form(..., max_length=64), password: str = Form(..., max_length=128)):
    ip = request.headers.get("x-real-ip") or request.client.host
    if auth.is_locked_out(ip):
        return templates.TemplateResponse(request, "login.html",
                                          {"error": "Too many attempts. Try again in 5 minutes."}, status_code=429)
    user = auth.authenticate(username, password)
    if user is None:
        auth.record_failure(ip)
        return templates.TemplateResponse(request, "login.html",
                                          {"error": "Wrong username or password."}, status_code=401)
    request.session.clear()
    request.session["user_id"] = user.id
    return RedirectResponse("/dashboard", status_code=303)


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    try:
        user = auth.current_user(request)
    except HTTPException:
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(request, "dashboard.html", {"user": user})

def owned_device(device_id: str, user: User) -> Device:
    with SessionLocal() as db:
        device = db.get(Device, device_id)
    if device is None or device.owner_id != user.id:
        raise HTTPException(404, "Device not found")
    return device


@app.get("/api/devices")
def list_devices(user: User = Depends(auth.current_user)):
    with SessionLocal() as db:
        devices = db.query(Device).filter_by(owner_id=user.id).order_by(Device.id).all()
        out = []
        for d in devices:
            last = db.query(Reading).filter_by(device_id=d.id).order_by(Reading.id.desc()).first()
            out.append({
                "id": d.id, "name": d.name, "online": d.online,
                "last_seen": iso(d.last_seen) if d.last_seen else None,
                "latest": last.get_data() | {"received_at": iso(last.received_at)} if last else None,
            })
    return out


@app.get("/api/devices/{device_id}/readings")
def readings(device_id: str, hours: int = 6, user: User = Depends(auth.current_user)):
    owned_device(device_id, user)
    hours = max(1, min(hours, 24 * 7))
    since = utcnow() - timedelta(hours=hours)
    with SessionLocal() as db:
        rows = (db.query(Reading).filter(Reading.device_id == device_id, Reading.received_at >= since)
                .order_by(Reading.id).all())
    return [r.get_data() | {"received_at": iso(r.received_at)} for r in rows]


@app.get("/api/devices/{device_id}/events")
def events(device_id: str, user: User = Depends(auth.current_user)):
    owned_device(device_id, user)
    with SessionLocal() as db:
        rows = db.query(Event).filter_by(device_id=device_id).order_by(Event.id.desc()).limit(20).all()
    return [{"kind": e.kind, "message": e.message, "created_at": iso(e.created_at)} for e in rows]


class Command(BaseModel):
    action: str = Field(pattern="^(buzz|interval)$")
    value: int | None = Field(default=None, ge=2, le=3600)


@app.post("/api/devices/{device_id}/command")
def command(device_id: str, cmd: Command, user: User = Depends(auth.current_user)):
    owned_device(device_id, user)
    if not mqtt_client.send_command(device_id, cmd.model_dump(exclude_none=True)):
        raise HTTPException(503, "Broker not connected")
    with SessionLocal() as db:
        db.add(Event(device_id=device_id, kind="command", message=f"{user.username} sent {cmd.action}"))
        db.commit()
    return {"sent": True}