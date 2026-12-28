"""Google sign-in, a saved medicine list, and counting clicks. All three use Neon and none is needed to use the app.

Neon Auth holds the accounts. Its cookies are passed on under our own address, so they also work in browsers that block other sites'
cookies. The two addresses below are public, not secrets: the database's own rules decide what each visitor may do.
A click is stored with the time, the site and phone or computer. No name, email or IP address.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

AUTH = os.environ.get("NEON_AUTH_BASE_URL", "https://ep-crimson-snow-br2gdjkp.neonauth.c-6.ap-southeast-1.aws.neon.tech/neondb/auth")
DATA = os.environ.get("NEON_DATA_API_URL", "https://ep-crimson-snow-br2gdjkp.apirest.c-6.ap-southeast-1.aws.neon.tech/neondb/rest/v1")
SITES = {"https://s-twin.vercel.app", "https://s-twin-bharat.onrender.com", "http://localhost:8200"}
CLICKS = {"guest", "google", "medicine", "prescription", "word", "food", "photo"}
COOKIE = re.compile(r"(__Secure-neon-auth[\w.-]*)=([^;\s]*)")


class AccountError(RuntimeError):
    pass


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


_open = urllib.request.build_opener(_Stay).open


def _call(url, method="GET", body=None, **headers):
    data = None if body is None else json.dumps(body).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "s-twin", **{k.replace("_", "-"): v for k, v in headers.items() if v}}
    try:
        with _open(urllib.request.Request(url, data, headers, method=method), timeout=15) as r:
            text = r.read()
            return (json.loads(text) if text.strip() else None), r.headers.get_all("Set-Cookie") or []
    except (OSError, ValueError) as e:
        raise AccountError(repr(e))


def _mine(cookies):
    """Only Neon's own cookies are passed on."""
    return "; ".join(f"{k}={v}" for k, v in COOKIE.findall(cookies or ""))


def _ours(set_cookies):
    """The same cookies, set for our own address."""
    out = []
    for c in set_cookies:
        first, *rest = [p.strip() for p in c.split(";")]
        if COOKIE.match(first):
            age = [p for p in rest if p.lower().startswith(("max-age=", "expires="))]
            out.append("; ".join([first, *age, "Path=/api", "HttpOnly", "Secure", "SameSite=Lax"]))
    return out


def login(site):
    """(address of Google's page, cookies)."""
    d, cookies = _call(f"{AUTH}/sign-in/social", "POST", dict(provider="google", callbackURL=f"{site}/", errorCallbackURL=f"{site}/", disableRedirect=True),
                       Origin=site, x_neon_auth_middleware="true")
    if not str(d.get("url", "")).startswith("https://"):
        raise AccountError("no address to go to")
    return d["url"], _ours(cookies)


def person(cookies, site, verifier=None):
    """(first name or None, cookies). The verifier comes back from Google once and turns into a session."""
    mine = _mine(cookies)
    if not mine:
        return None, []
    query = "?" + urllib.parse.urlencode({"neon_auth_session_verifier": verifier}) if verifier else ""
    d, new = _call(f"{AUTH}/get-session{query}", Cookie=mine, Origin=site, x_neon_auth_middleware="true")
    user = (d or {}).get("user")
    return ((user.get("name") or "").split(" ")[0][:40] or "you") if user else None, _ours(new)


def logout(cookies, site):
    _, new = _call(f"{AUTH}/sign-out", "POST", {}, Cookie=_mine(cookies), Origin=site, x_neon_auth_middleware="true")
    return _ours(new)


def _token(cookies, site):
    d, _ = _call(f"{AUTH}/token", Cookie=_mine(cookies), Origin=site, x_neon_auth_middleware="true")
    return "Bearer " + d["token"]


def saved_list(cookies, site):
    rows, _ = _call(f"{DATA}/lists?select=items", Authorization=_token(cookies, site))
    return rows[0]["items"] if rows else []


def save_list(cookies, site, items):
    """The database only ever lets a person touch their own row."""
    token = _token(cookies, site)
    if items:
        _call(f"{DATA}/lists?on_conflict=user_id", "POST", dict(items=items), Authorization=token, Prefer="resolution=merge-duplicates,return=minimal")
    else:
        _call(f"{DATA}/lists?user_id=not.is.null", "DELETE", Authorization=token, Prefer="return=minimal")


class Clicks:
    """Adds one row per click, in the background, so a slow database never slows the page."""

    def __init__(self):
        self.token, self.until, self.lock = None, 0, threading.Lock()

    def add(self, what, site, phone):
        threading.Thread(target=self._send, args=(dict(what=what, site=site.split("//")[-1], device="phone" if phone else "computer"),), daemon=True).start()

    def _send(self, row):
        for _ in range(3):
            try:
                with self.lock:
                    if time.time() > self.until:
                        self.token, self.until = _call(f"{AUTH}/token/anonymous")[0]["token"], time.time() + 1800
                return _call(f"{DATA}/visits", "POST", row, Authorization="Bearer " + self.token, Prefer="return=minimal")
            except AccountError as e:
                print("click not saved:", e, flush=True)
                self.until = 0
                time.sleep(2)
