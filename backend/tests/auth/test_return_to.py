import pytest

from aiad.auth.return_to import safe_return_to


@pytest.mark.req("REQ-050")
@pytest.mark.parametrize(
    "hostile",
    [
        "//evil.example",
        "/\\evil.example",
        "/%2F%2Fevil.example",
        "%2F%5Cevil",
        "javascript:alert(1)",
        "http://evil.example/",
        "https://evil.example",
        "evil.example",
        "\\evil",
        "/%5Cevil",
        "/%252F%252Fevil.example",
        "/%25252F%25252Fevil.example",
        "/%2f/evil",
        "%252Fevil",
        "/.//evil",
        "/a//b",
        "/a\nb",
        "/a%0d%0aSet-Cookie:x=1",
        "/a%00b",
        "/\x7f",
        "",
        None,
    ],
)
def test_req050_hostile_return_to_falls_back_to_root(hostile: str | None) -> None:
    assert safe_return_to(hostile) == "/"


@pytest.mark.req("REQ-050")
@pytest.mark.parametrize(
    "value", ["/", "/dashboards/1?x=2", "/clients/42#top", "/a%20b", "/search?q=caf%C3%A9"]
)
def test_req050_same_origin_path_is_kept(value: str) -> None:
    assert safe_return_to(value) == value
