# Third-Party Libraries
import pytest

# Local Application Imports
from app import user

LOGIN_OK = {
    "status": "success",
    "data": {"token_type": "Bearer", "access_token": "test-token"},
}


@pytest.fixture
def fake_login(monkeypatch):
    """
    Run login() with fake browser logins and no network or Chrome.
    outcomes: one entry per browser_login call, "ok" or "fail".
    Returns the number of browser_login calls made.
    """
    monkeypatch.setenv("USER_NUMBER", "000001")
    monkeypatch.setenv("USER_PASSWORD", "test-password")
    monkeypatch.setattr(user, "get_user_agent", lambda: "test-agent")
    monkeypatch.setattr(user, "fetch_user_detail", lambda session, field: None)

    def setup(outcomes: list[str]) -> list[int]:
        attempts = [0]
        outcome_iter = iter(outcomes)

        def browser_login(user_number: str, user_password: str) -> dict:
            attempts[0] += 1
            if next(outcome_iter) == "fail":
                raise RuntimeError(
                    "PLAYWRIGHT LOGIN FAILED: Security verification failed"
                )
            return LOGIN_OK

        monkeypatch.setattr(user, "browser_login", browser_login)
        return attempts

    return setup


def test_login_retries_once_and_sets_token(fake_login):
    attempts = fake_login(["fail", "ok"])

    session = user.login()

    assert attempts[0] == 2
    assert session.headers["Authorization"] == "Bearer test-token"
    assert session.headers["User-Agent"] == "test-agent"


def test_login_gives_up_after_two_failures(fake_login):
    attempts = fake_login(["fail", "fail", "ok"])

    with pytest.raises(RuntimeError, match="LOGIN FAILED after 2 attempts"):
        user.login()
    assert attempts[0] == 2


def test_login_without_credentials_never_opens_browser(fake_login, monkeypatch):
    attempts = fake_login(["ok"])
    monkeypatch.delenv("USER_PASSWORD")

    with pytest.raises(RuntimeError, match="missing env variable"):
        user.login()
    assert attempts[0] == 0
