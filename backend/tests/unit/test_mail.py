import smtplib

import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.integrations import mail


@pytest.fixture
def server(monkeypatch):
    """A stand-in mail server that keeps what it was asked to do."""
    done = []

    class Fake:
        def __init__(self, host, port, timeout):
            done.append((host, port))

        __enter__ = lambda self: self  # noqa: E731
        __exit__ = lambda self, *_: None  # noqa: E731

        def starttls(self, context):
            done.append("encrypted")

        def login(self, name, password):
            if password == "wrong":
                raise smtplib.SMTPAuthenticationError(535, b"no")
            done.append(name)

        def send_message(self, message):
            done.append(message)

    monkeypatch.setattr(smtplib, "SMTP", Fake)
    settings = get_settings()
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_username", "sender@example.com")
    monkeypatch.setattr(settings, "smtp_password", SecretStr("right"))
    return done


def test_a_code_is_sent_encrypted_as_text_and_html(server):
    mail.send("someone@example.com", "Your code", "123456 is <your> code.", "123456")
    where, encrypted, name, message = server
    assert (where, encrypted, name) == (
        ("smtp.example.com", 587),
        "encrypted",
        "sender@example.com",
    )
    assert message["To"] == "someone@example.com"
    plain, page = (part.get_content() for part in message.iter_parts())
    assert "123456 is <your> code." in plain
    assert "123456</p>" in page
    assert "&lt;your&gt;" in page


def test_sample_addresses_are_never_sent_to_the_server(server, monkeypatch):
    monkeypatch.setattr(mail, "get_redis", _Redis)
    mail.send("patient@sample.pulseiq.example", "Your code", "123456", "123456")
    assert server == []


class _Redis:
    def pipeline(self):
        return self

    __enter__ = pipeline

    def __exit__(self, *_):
        return None

    lpush = ltrim = expire = execute = lambda self, *_: None


def test_the_check_says_what_is_wrong(server, monkeypatch):
    assert mail.check("me@example.com").startswith("Sent")
    monkeypatch.setattr(get_settings(), "smtp_password", SecretStr("wrong"))
    assert "refused the login" in mail.check("me@example.com")
    monkeypatch.setattr(get_settings(), "smtp_host", None)
    assert "No mail server" in mail.check("me@example.com")
