"""Desktop widget for a Midea Xtreme Save on the local network."""

from __future__ import annotations

import asyncio
import ctypes
import json
import os
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import TypedDict

import aiohttp
import webview
from midealan.cloud import get_midea_cloud
from midealan.const import DeviceType, ProtocolVersion
from midealan.device import AuthException, MideaDevice
from midealan.devices import device_selector
from midealan.discover import discover
from midealan.exceptions import SocketException
from webview.window import FixPoint

def _bundle() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if isinstance(meipass, str):
        return Path(meipass)
    return Path(__file__).resolve().parent


def _data() -> Path:
    if getattr(sys, "frozen", False):
        base = os.environ.get("LOCALAPPDATA")
        folder = Path(base) / "Ar" if base else Path.home() / "Ar"
        folder.mkdir(parents=True, exist_ok=True)
        return folder
    return Path(__file__).resolve().parent


BUNDLE = _bundle()
ROOT = _data()
CACHE = ROOT / "device.json"
ACCOUNT = ROOT / "account.json"
CLOUD = "SmartHome"
ANCHOR = FixPoint.NORTH | FixPoint.EAST
FACE = (344, 180)
OPEN = (704, 380)
GATE = (344, 420)

MODE_TO_CODE: dict[str, int] = {
    "auto": 1,
    "cool": 2,
    "dry": 3,
    "heat": 4,
    "fan": 5,
}
CODE_TO_MODE: dict[int, str] = {code: name for name, code in MODE_TO_CODE.items()}
FAN_CODES: dict[str, int] = {
    "auto": 102,
    "silent": 20,
    "low": 40,
    "medium": 60,
    "high": 80,
    "full": 100,
}


class Snapshot(TypedDict):
    connected: bool
    power: bool
    mode: str
    target: float
    ambient: float | None
    fan: str
    swing: bool
    eco: bool
    turbo: bool
    display: bool
    schedule: str
    error: str
    min: float
    max: float


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _flag(value: object) -> bool:
    if isinstance(value, bool):
        return value
    number = _number(value)
    return number is not None and number != 0


def fan_name(code: int) -> str:
    best = "auto"
    best_gap = 10**9
    for name, value in FAN_CODES.items():
        gap = abs(value - code)
        if gap < best_gap:
            best = name
            best_gap = gap
    return best


def minutes_until(hhmm: str, now: datetime) -> int:
    hour_text, minute_text = hhmm.split(":")
    target = now.replace(
        hour=int(hour_text),
        minute=int(minute_text),
        second=0,
        microsecond=0,
    )
    if target <= now:
        target += timedelta(days=1)
    return max(int((target - now).total_seconds() // 60), 1)


def _check() -> None:
    moment = datetime(2026, 10, 28, 22, 0)
    assert minutes_until("23:30", moment) == 90
    assert minutes_until("08:00", moment) == 600
    assert fan_name(60) == "medium"
    assert fan_name(102) == "auto"
    assert MODE_TO_CODE["heat"] == 4


class Api:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._dev: MideaDevice | None = None
        self._error = ""
        self._window: webview.Window | None = None
        self._span = GATE
        self._glide_id = 0

    def bind(self, window: webview.Window) -> None:
        self._window = window

    def set_screen(self, screen: str) -> None:
        sizes: dict[str, tuple[int, int]] = {
            "gate": GATE,
            "widget": FACE,
            "full": OPEN,
        }
        self._glide(sizes.get(screen, FACE))

    def _glide(self, target: tuple[int, int]) -> None:
        if self._window is None:
            return
        self._glide_id += 1
        token = self._glide_id
        start = self._span
        begun = time.monotonic()

        def step() -> None:
            if token != self._glide_id or self._window is None:
                return
            t = min(1.0, (time.monotonic() - begun) / 0.18)
            eased = 1 - (1 - t) ** 3
            width = round(start[0] + (target[0] - start[0]) * eased)
            height = round(start[1] + (target[1] - start[1]) * eased)
            self._span = (width, height)
            try:
                self._window.resize(width, height, ANCHOR)
            except Exception:
                return
            if t < 1:
                timer = threading.Timer(0.016, step)
                timer.daemon = True
                timer.start()

        step()

    def set_expanded(self, expanded: bool) -> None:
        self.set_screen("full" if expanded else "widget")

    def account(self) -> dict[str, str]:
        if not ACCOUNT.exists():
            return {"email": ""}
        try:
            data = json.loads(ACCOUNT.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"email": ""}
        email = data.get("email", "")
        return {"email": email if isinstance(email, str) else ""}

    def close(self) -> None:
        self._release()
        if self._window is not None:
            self._window.destroy()

    def state(self) -> Snapshot:
        with self._lock:
            return self._snapshot()

    def connect(self, email: str, password: str) -> Snapshot:
        with self._lock:
            try:
                self._connect(email.strip(), password)
                self._error = ""
            except (OSError, RuntimeError, AuthException, SocketException) as exc:
                self._error = str(exc) or "Não consegui conectar."
            except aiohttp.ClientError:
                self._error = "Não alcancei o SmartHome. Se o Windows perguntar, escolha Allow."
            return self._snapshot()

    def set_power(self, on: bool) -> Snapshot:
        return self._apply("power", bool(on))

    def set_mode(self, mode: str) -> Snapshot:
        code = MODE_TO_CODE.get(mode)
        if code is None:
            return self._snapshot()
        return self._apply("mode", code)

    def set_target(self, temp: float) -> Snapshot:
        if self._dev is None:
            return self._snapshot()
        limits = self._limits()
        value = min(max(float(temp), limits[0]), limits[1])
        return self._apply("target_temperature", value)

    def set_fan(self, name: str) -> Snapshot:
        code = FAN_CODES.get(name)
        if code is None:
            return self._snapshot()
        return self._apply("fan_speed", code)

    def set_toggle(self, name: str, on: bool) -> Snapshot:
        attr = {
            "swing": "swing_vertical",
            "eco": "eco_mode",
            "turbo": "boost_mode",
            "display": "screen_display",
        }.get(name)
        if attr is None:
            return self._snapshot()
        return self._apply(attr, bool(on))

    def set_off_at(self, hhmm: str) -> Snapshot:
        minutes = 0 if not hhmm else minutes_until(hhmm, datetime.now())
        return self._apply("power_off_timer", minutes)

    def try_cached(self) -> None:
        if not CACHE.exists():
            return
        saved = json.loads(CACHE.read_text(encoding="utf-8"))
        with self._lock:
            try:
                found = self._find(int(saved["device_id"]))
                dev = self._open(found, str(saved["token"]), str(saved["key"]))
                self._dev = dev
                self._error = ""
            except (OSError, RuntimeError, AuthException, SocketException, KeyError, ValueError, TypeError) as exc:
                self._error = str(exc) or "A chave salva não abriu o ar."

    def _apply(self, attr: str, value: bool | float | int | str) -> Snapshot:
        with self._lock:
            if self._dev is None:
                return self._snapshot()
            try:
                self._dev.set_attribute(attr, value)
            except (OSError, SocketException):
                self._error = "Perdi a conexão com o ar."
                return self._snapshot()
            # The library only caches power on a mode change. A later command
            # is built from that cache, so a stale power=False turns the unit off.
            cached = self._dev._attributes
            if attr in cached:
                cached[attr] = value
            return self._snapshot()

    def _release(self) -> None:
        dev = self._dev
        self._dev = None
        if dev is not None:
            dev.close()

    def _connect(self, email: str, password: str) -> None:
        self._release()
        found = self._find(None)
        keys = asyncio.run(_cloud_keys(int(found["device_id"]), email, password))
        last = "A nuvem não devolveu uma chave que abra o aparelho."
        for item in keys:
            token = str(item.get("token", ""))
            key = str(item.get("key", ""))
            try:
                self._dev = self._open(found, token, key)
                self._save(found, token, key)
                self._remember(email)
                return
            except (OSError, AuthException, SocketException) as exc:
                last = str(exc) or last
        raise RuntimeError(last)

    def _find(self, device_id: int | None) -> dict[str, object]:
        found = discover()
        chosen: dict[str, object] | None = None
        for info in found.values():
            if int(info["type"]) != int(DeviceType.AC):
                continue
            if device_id is not None and int(info["device_id"]) != device_id:
                continue
            chosen = info
            break
        if chosen is None:
            raise RuntimeError(
                "Não achei o ar nesta rede. Ele precisa estar no Wi-Fi 2,4 GHz, junto com este PC.",
            )
        return chosen

    def _open(self, info: dict[str, object], token: str, key: str) -> MideaDevice:
        protocol = info["protocol"]
        if not isinstance(protocol, ProtocolVersion):
            raise RuntimeError("Protocolo do ar não reconhecido.")
        mac = info.get("mac")
        serial = info.get("sn")
        dev = device_selector(
            name=str(info["device_id"]),
            device_id=int(str(info["device_id"])),
            device_type=int(str(info["type"])),
            ip_address=str(info["ip_address"]),
            port=int(str(info["port"])),
            token=token,
            key=key,
            device_protocol=protocol,
            model=str(info.get("model") or ""),
            subtype=0,
            customize="",
            mac=mac if isinstance(mac, str) else None,
            serial_number=serial if isinstance(serial, str) else None,
            cloud_name=CLOUD,
        )
        if not dev.connect():
            dev.close_socket()
            raise RuntimeError("O ar não aceitou a conexão.")
        try:
            dev.set_attribute("prompt_tone", False)
            dev.refresh_status(True)
        except Exception:
            dev.close_socket()
            raise
        dev.set_available(True)
        dev.set_refresh_interval(5)
        dev.daemon = True
        dev.open()
        return dev

    def _save(self, info: dict[str, object], token: str, key: str) -> None:
        payload = {
            "device_id": int(str(info["device_id"])),
            "token": token,
            "key": key,
        }
        CACHE.write_text(json.dumps(payload), encoding="utf-8")

    def _remember(self, email: str) -> None:
        ACCOUNT.write_text(json.dumps({"email": email}), encoding="utf-8")

    def _limits(self) -> tuple[float, float]:
        attrs = self._attrs()
        low = _number(attrs.get("min_temperature"))
        high = _number(attrs.get("max_temperature"))
        return (low if low is not None else 16.0, high if high is not None else 30.0)

    def _attrs(self) -> dict[str, object]:
        if self._dev is None:
            return {}
        raw = self._dev.attributes
        return {str(key): value for key, value in raw.items()}

    def _snapshot(self) -> Snapshot:
        attrs = self._attrs()
        mode_code = attrs.get("mode")
        mode = CODE_TO_MODE.get(mode_code, "cool") if isinstance(mode_code, int) and not isinstance(mode_code, bool) else "cool"
        fan_code = attrs.get("fan_speed")
        fan = fan_name(fan_code) if isinstance(fan_code, int) and not isinstance(fan_code, bool) else "auto"
        ambient = _number(attrs.get("indoor_temperature"))
        target = _number(attrs.get("target_temperature"))
        remaining = _number(attrs.get("power_off_timer"))
        if remaining is not None and remaining > 0:
            schedule = "Desliga em " + str(int(remaining)) + " min"
        else:
            schedule = "Sem horário"
        low, high = self._limits() if self._dev is not None else (16.0, 30.0)
        return {
            "connected": self._dev is not None,
            "power": _flag(attrs.get("power")),
            "mode": mode,
            "target": target if target is not None else 24.0,
            "ambient": ambient,
            "fan": fan,
            "swing": bool(attrs.get("swing_vertical")),
            "eco": bool(attrs.get("eco_mode")),
            "turbo": bool(attrs.get("boost_mode")),
            "display": bool(attrs.get("screen_display")),
            "schedule": schedule,
            "error": self._error,
            "min": low,
            "max": high,
        }


async def _cloud_keys(device_id: int, email: str, password: str) -> list[dict[str, object]]:
    async with aiohttp.ClientSession() as session:
        cloud = get_midea_cloud(
            cloud_name=CLOUD,
            session=session,
            account=email,
            password=password,
        )
        if not await cloud.login():
            raise RuntimeError("A conta SmartHome não entrou. Confira e-mail e senha.")
        found = await cloud.get_cloud_keys(device_id)
        return [item for item in found.values() if item.get("token") and item.get("key")]


def _round_corners(window: webview.Window) -> None:
    native = window.native
    if native is None or not hasattr(native, "Handle"):
        return
    preference = ctypes.c_int(2)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(
        int(native.Handle.ToInt32()),
        33,
        ctypes.byref(preference),
        ctypes.sizeof(preference),
    )


def _dock(window: webview.Window) -> None:
    found = webview.screens
    if not found:
        return
    screen = found[0]
    margin = 16
    window.move(screen.x + screen.width - FACE[0] - margin, screen.y + margin)


def main() -> None:
    _check()
    api = Api()
    window = webview.create_window(
        "Ar",
        str(BUNDLE / "preview.html"),
        js_api=api,
        width=GATE[0],
        height=GATE[1],
        min_size=FACE,
        resizable=False,
        frameless=True,
        easy_drag=False,
        on_top=True,
        background_color="#1a1e24",
    )
    api.bind(window)

    def _ready() -> None:
        _round_corners(window)
        _dock(window)
        threading.Thread(target=api.try_cached, daemon=True).start()

    window.events.loaded += _ready
    webview.start()


if __name__ == "__main__":
    main()
