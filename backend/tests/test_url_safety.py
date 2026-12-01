import pytest

from backend.app.services.url_safety import UnsafeUrlError, UrlGuard, is_public_ip


def make_guard(mapping: dict[str, list[str]]) -> UrlGuard:
    def resolver(host: str) -> list[str]:
        if host not in mapping:
            raise OSError("no such host")
        return mapping[host]

    return UrlGuard(resolver=resolver)


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("93.184.216.34", True),
        ("2606:4700:4700::1111", True),
        ("127.0.0.1", False),
        ("10.1.2.3", False),
        ("172.16.0.5", False),
        ("192.168.1.1", False),
        ("169.254.169.254", False),
        ("100.64.0.1", False),
        ("0.0.0.0", False),
        ("::1", False),
        ("fe80::1", False),
        ("fd00::1", False),
        ("::ffff:127.0.0.1", False),
        ("224.0.0.1", False),
    ],
)
def test_is_public_ip(address: str, expected: bool) -> None:
    assert is_public_ip(address) is expected


def test_public_hostname_is_allowed() -> None:
    guard = make_guard({"example.com": ["93.184.216.34"]})
    assert guard.validate("https://example.com/page") == "https://example.com/page"


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/api",
        "http://[::1]/",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost/",
        "http://printer.local/",
        "http://metadata.google.internal/",
        "http://rebind.example/",  # resolves to a private address
        "http://mixed.example/",  # any private record is enough to block
    ],
)
def test_private_destinations_are_blocked(url: str) -> None:
    guard = make_guard({"rebind.example": ["10.0.0.7"], "mixed.example": ["93.184.216.34", "192.168.0.10"]})
    with pytest.raises(UnsafeUrlError):
        guard.validate(url)


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/",
        "javascript:alert(1)",
        "https://user:pw@example.com/",
        "https:///nohost",
    ],
)
def test_bad_schemes_and_credentials_are_rejected(url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        make_guard({"example.com": ["93.184.216.34"]}).validate(url)


def test_unresolvable_host_is_rejected() -> None:
    with pytest.raises(UnsafeUrlError, match="could not be resolved"):
        make_guard({}).validate("https://nope.invalid/")


def test_allow_private_bypasses_network_checks() -> None:
    guard = UrlGuard(allow_private=True)
    assert guard.is_allowed("http://127.0.0.1:5173/")
    assert not guard.is_allowed("file:///etc/passwd")


def test_host_verdicts_are_cached() -> None:
    calls: list[str] = []

    def resolver(host: str) -> list[str]:
        calls.append(host)
        return ["93.184.216.34"]

    guard = UrlGuard(resolver=resolver)
    for _ in range(5):
        guard.validate("https://example.com/a")
    assert calls == ["example.com"]
