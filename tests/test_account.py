import pytest

from stwin import account


def test_cookies_move_to_our_address_and_nothing_else_does():
    got = account._ours(["__Secure-neon-auth.session_token=a.b%3D; Max-Age=600; Path=/; HttpOnly; Secure; SameSite=None; Partitioned", "other=1; Path=/"])
    assert got == ["__Secure-neon-auth.session_token=a.b%3D; Max-Age=600; Path=/api; HttpOnly; Secure; SameSite=Lax"]


def test_only_neon_cookies_are_sent_on():
    assert account._mine("x=1; __Secure-neon-auth.session_token=abc; y=2") == "__Secure-neon-auth.session_token=abc"


def test_a_guest_never_calls_neon(monkeypatch):
    monkeypatch.setattr(account, "_call", lambda *a, **k: pytest.fail("called"))
    assert account.person("x=1", "https://s-twin.vercel.app") == (None, [])


def test_a_failed_click_does_not_stop_the_app(monkeypatch):
    monkeypatch.setattr(account.time, "sleep", lambda s: None)
    monkeypatch.setattr(account, "_call", lambda *a, **k: (_ for _ in ()).throw(account.AccountError("down")))
    assert account.Clicks()._send(dict(what="guest")) is None
