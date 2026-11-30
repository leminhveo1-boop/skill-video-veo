# -*- coding: utf-8 -*-
"""
WebSocket Bridge (:9888) & HTTP Callback (:8100) cho Extension Chrome `LeVietTung_autoveo`.
Kết nối trực tiếp với Extension đang mở trên trình duyệt (ws://127.0.0.1:9888),
đồng bộ Bearer Token (ya29.*), Cookies Google Flow, Email tài khoản và giải reCAPTCHA.
"""

import asyncio
import json
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

import websockets

SKILL_DIR = Path(__file__).resolve().parent
WS_PORT = 9888
CALLBACK_PORT = 8100

_WS_CLIENTS = set()
_WS_LOOP: Optional[asyncio.AbstractEventLoop] = None
_WS_THREAD: Optional[threading.Thread] = None
_CB_THREAD: Optional[threading.Thread] = None
_ACTIVE_BRIDGE = None
_LAST_FLOW_TOKEN = ""
_LAST_FLOW_EMAIL = ""
_LAST_COOKIE_HEADER = ""
_SYNC_LOCK = threading.Lock()


def _save_cookie_header_to_storage(cookie_header: str, profile_name: str = "leviettung04") -> bool:
    """Chuyển chuỗi cookieHeader từ Extension thành file cookies/<profile>.json chuẩn Playwright."""
    if not cookie_header or "=" not in cookie_header:
        return False
    cookies_list = []
    seen = set()
    for part in cookie_header.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, val = part.split("=", 1)
        name = name.strip()
        val = val.strip()
        if not name or not val:
            continue
        for dom in (".google.com", "labs.google", "flow.google.com"):
            key = (name, dom)
            if key in seen:
                continue
            seen.add(key)
            cookies_list.append({
                "name": name,
                "value": val,
                "domain": dom,
                "path": "/",
                "expires": -1,
                "httpOnly": False,
                "secure": True,
                "sameSite": "None",
            })

    if not cookies_list:
        return False

    payload = {"cookies": cookies_list, "origins": []}
    targets = [
        SKILL_DIR / "cookies" / f"{profile_name}.json",
        SKILL_DIR / "data" / "google_flow_grok" / "cookies" / f"{profile_name}.json",
    ]
    for t in targets:
        try:
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    return True


def _sync_account_from_extension(flow_token: str = "", email: str = "", profile_name: str = "leviettung04") -> Optional[str]:
    """Tự động lưu tài khoản Google Flow từ Extension vào AccountManager & Flow Registry."""
    global _LAST_FLOW_TOKEN, _LAST_FLOW_EMAIL
    with _SYNC_LOCK:
        import grok_video_tool as gvt

        tok = (flow_token or _LAST_FLOW_TOKEN or "").strip()
        em = (email or _LAST_FLOW_EMAIL or "").strip()

        if tok and (tok.startswith("ya29.") or tok.startswith("flow_cookie:")):
            _LAST_FLOW_TOKEN = tok
            if not em:
                try:
                    ok, info = gvt.GoogleTokenRefreshWorker._check_token(tok)
                    if ok and "@" in str(info):
                        em = str(info).strip()
                except Exception:
                    pass

        if em and "@" in em:
            _LAST_FLOW_EMAIL = em

        if not tok and not em:
            return None

        eff_email = em or "flow_extension@gmail.com"
        acc_name = f"Google_{eff_email}"
        proj_id = getattr(gvt, "DEFAULT_PROJECT_ID", "") or "default"

        try:
            acc_mgr = gvt.AccountManager()
            if em and em != "flow_extension@gmail.com":
                acc_mgr.accounts = [a for a in acc_mgr.accounts if a.name != "Google_flow_extension@gmail.com"]

            exists = False
            for a in acc_mgr.accounts:
                if a.name == acc_name or getattr(a, "profile_name", "") == profile_name:
                    a.name = acc_name
                    if tok:
                        a.api_key = tok
                    if not a.proxy_url:
                        a.proxy_url = proj_id
                    a.profile_name = profile_name
                    a.active = True
                    exists = True
                    break
            if not exists:
                acc_mgr.accounts.append(
                    gvt.Account(
                        name=acc_name,
                        proxy_url=proj_id,
                        api_key=tok,
                        profile_name=profile_name,
                        active=True,
                    )
                )
            acc_mgr.save()
            try:
                root_acc_file = SKILL_DIR / "accounts.json"
                rows = [
                    {
                        "name": a.name,
                        "proxy_url": a.proxy_url,
                        "api_key": a.api_key,
                        "profile_name": getattr(a, "profile_name", ""),
                        "active": a.active,
                    }
                    for a in acc_mgr.accounts
                ]
                root_acc_file.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass

            gvt._upsert_flow_profile_registry(eff_email, profile_name, proj_id, mark_login=True)
        except Exception as e:
            print(f"[WS-Bridge] Lỗi lưu tài khoản: {e}", flush=True)

        return eff_email


def _process_extension_message(msg: Dict[str, Any]):
    """Xử lý message từ cả WebSocket (:9888) và HTTP Callback (:8100)."""
    global _LAST_COOKIE_HEADER
    if _ACTIVE_BRIDGE is not None:
        _ACTIVE_BRIDGE.record_extension_heartbeat(version="1.0", profile_id="leviettung04", has_flow_tab=True)

    mid = msg.get("id")
    if mid == "init_cookies":
        res = msg.get("result") or {}
        chdr = res.get("cookieHeader") or ""
        if chdr:
            _LAST_COOKIE_HEADER = chdr
            _save_cookie_header_to_storage(chdr, "leviettung04")
            _sync_account_from_extension(flow_token=f"flow_cookie:{chdr}")
            print(f"🍪 [WS-Bridge] Đã đồng bộ {res.get('count', 0)} cookies từ trình duyệt!", flush=True)
        return

    if mid in ("init_session_flow", "init_session_labs"):
        data = msg.get("data")
        if isinstance(data, dict):
            tok = data.get("accessToken") or data.get("access_token") or ""
            user = data.get("user") if isinstance(data.get("user"), dict) else {}
            em = user.get("email") or ""
            if tok or em:
                synced_em = _sync_account_from_extension(flow_token=tok, email=em)
                print(f"✅ [WS-Bridge] Đã đồng bộ phiên Google Flow: {synced_em}", flush=True)
        return

    if mid and _ACTIVE_BRIDGE is not None:
        with _ACTIVE_BRIDGE._results_lock:
            q = _ACTIVE_BRIDGE._results.get(mid)
        if q is not None:
            res = msg.get("result") if isinstance(msg.get("result"), dict) else {}
            tok = res.get("token") or ""
            err = res.get("error") or msg.get("error") or ""
            if tok:
                q.put({"success": True, "token": tok})
            else:
                q.put({"success": False, "error": err or "CAPTCHA_FAILED"})


async def _ws_handler(websocket):
    _WS_CLIENTS.add(websocket)
    if _ACTIVE_BRIDGE is not None:
        _ACTIVE_BRIDGE.record_extension_heartbeat(version="1.0", profile_id="leviettung04", has_flow_tab=True)
    print("🟢 [WS-Bridge :9888] Đã kết nối với Extension LeVietTung_autoveo trên trình duyệt!", flush=True)

    try:
        await websocket.send(json.dumps({"id": "init_cookies", "method": "get_cookies"}))
        await websocket.send(json.dumps({
            "id": "init_session_flow",
            "method": "trpc_request",
            "params": {"url": "https://flow.google.com/fx/api/auth/session", "method": "GET"},
        }))
        await websocket.send(json.dumps({
            "id": "init_session_labs",
            "method": "trpc_request",
            "params": {"url": "https://labs.google/fx/api/auth/session", "method": "GET"},
        }))
    except Exception:
        pass

    try:
        async for raw_msg in websocket:
            if _ACTIVE_BRIDGE is not None:
                _ACTIVE_BRIDGE.record_extension_heartbeat(version="1.0", profile_id="leviettung04", has_flow_tab=True)
            try:
                msg = json.loads(raw_msg)
            except Exception:
                continue

            mtype = msg.get("type")
            if mtype == "ping":
                await websocket.send(json.dumps({"type": "pong"}))
                continue

            if mtype == "extension_ready":
                print(f"✨ [WS-Bridge :9888] Extension Ready (flowKeyPresent={msg.get('flowKeyPresent')})", flush=True)
                await websocket.send(json.dumps({"id": "init_cookies", "method": "get_cookies"}))
                if not msg.get("flowKeyPresent"):
                    await websocket.send(json.dumps({
                        "id": "warmup_captcha",
                        "method": "solve_captcha",
                        "params": {"captchaAction": "IMAGE_GENERATION"},
                    }))
                continue

            if mtype == "token_captured":
                fk = msg.get("flowKey") or ""
                if fk:
                    em = _sync_account_from_extension(flow_token=fk)
                    print(f"🔑 [WS-Bridge :9888] Đã bắt được Bearer Token từ Extension ({em}): {fk[:18]}...", flush=True)
                    await websocket.send(json.dumps({"id": "init_cookies", "method": "get_cookies"}))
                continue

            _process_extension_message(msg)
    except Exception:
        pass
    finally:
        _WS_CLIENTS.discard(websocket)


def _start_callback_http_server():
    global _CB_THREAD
    if _CB_THREAD is not None and _CB_THREAD.is_alive():
        return

    class _CallbackHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                msg = json.loads(raw.decode("utf-8", errors="replace"))
                if isinstance(msg, dict):
                    _process_extension_message(msg)
            except Exception:
                pass
            resp = b'{"ok":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(resp)

    def _run_cb():
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", CALLBACK_PORT), _CallbackHandler)
            srv.serve_forever()
        except Exception:
            pass

    _CB_THREAD = threading.Thread(target=_run_cb, daemon=True)
    _CB_THREAD.start()


def start_ws_bridge_server(bridge_instance=None):
    global _WS_LOOP, _WS_THREAD, _ACTIVE_BRIDGE
    if bridge_instance is not None:
        _ACTIVE_BRIDGE = bridge_instance

    _start_callback_http_server()

    if _WS_THREAD is not None and _WS_THREAD.is_alive():
        return

    def _run():
        global _WS_LOOP
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        _WS_LOOP = loop

        async def _serve():
            async with websockets.serve(_ws_handler, "127.0.0.1", WS_PORT):
                print(f"🚀 [WS-Bridge] Đang lắng nghe Extension LeVietTung_autoveo tại ws://127.0.0.1:{WS_PORT}", flush=True)
                await asyncio.Future()

        try:
            loop.run_until_complete(_serve())
        except Exception as e:
            print(f"⚠️ [WS-Bridge] Không thể mở cổng {WS_PORT}: {e}", flush=True)

    _WS_THREAD = threading.Thread(target=_run, daemon=True)
    _WS_THREAD.start()


def send_ws_command(payload: Dict[str, Any]) -> bool:
    """Gửi lệnh JSON qua WebSocket (:9888) tới Extension đang mở."""
    if not _WS_CLIENTS or _WS_LOOP is None:
        return False
    raw = json.dumps(payload)
    sent = False
    for ws in list(_WS_CLIENTS):
        try:
            asyncio.run_coroutine_threadsafe(ws.send(raw), _WS_LOOP)
            sent = True
        except Exception:
            pass
    return sent


def patch_gvt_captcha_bridge():
    """Tích hợp WebSocket :9888 vào CaptchaBridge của grok_video_tool."""
    import grok_video_tool as gvt

    if getattr(gvt.CaptchaBridge, "_ws_patched", False):
        return

    orig_start = gvt.CaptchaBridge.start
    orig_req = gvt.CaptchaBridge.request_recaptcha

    def _patched_start(self) -> bool:
        ok = orig_start(self)
        start_ws_bridge_server(self)
        return ok

    def _patched_request_recaptcha(self, action="VIDEO_GENERATION", timeout=35) -> Optional[str]:
        if _WS_CLIENTS:
            with self._request_lock:
                cmd_id = f"ws_cmd_{int(time.time()*1000)}_{random.randint(1000,9999)}"
                import queue
                result_q = queue.Queue()
                with self._results_lock:
                    self._results[cmd_id] = result_q
                try:
                    send_ws_command({
                        "id": cmd_id,
                        "method": "solve_captcha",
                        "params": {"captchaAction": action},
                    })
                    res = result_q.get(timeout=timeout)
                    if res.get("success") and res.get("token"):
                        self._last_token_time = time.time()
                        self._last_extension_error = None
                        return res.get("token")
                except Exception:
                    pass
                finally:
                    with self._results_lock:
                        self._results.pop(cmd_id, None)
        return orig_req(self, action=action, timeout=timeout)

    gvt.CaptchaBridge.start = _patched_start
    gvt.CaptchaBridge.request_recaptcha = _patched_request_recaptcha
    gvt.CaptchaBridge._ws_patched = True
