import sys
from unittest.mock import Mock

import pytest
import requests

from web_info_extractor import WebInfoExtractor, main, parse_html

PAGE = "https://example.test/docs/index.html"


@pytest.fixture(autouse=True)
def http_get(monkeypatch):
    """Keep every test offline, including tests that expect no request."""
    get = Mock(spec=requests.get)
    monkeypatch.setattr(requests, "get", get)
    return get


def run_cli(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["web-info-extractor", *args])
    return main()


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("<title>  News &amp;\n  updates </title>", "News & updates"),
        ("<h1>Page heading</h1>", ""),
        ("<title></title>", ""),
        ("<title> \t\n </title>", ""),
    ],
)
def test_page_title(html, expected):
    assert parse_html(html, PAGE) == (expected, [])


def test_links_keep_first_seen_order_after_resolution():
    html = """
        <a href=" z ">Z</a>
        <a href="/a">A</a>
        <a href="https://example.test/docs/z">Duplicate Z</a>
        <a href="../a">Duplicate A</a>
        <a href="http://other.test/path">HTTP</a>
        <a href="//cdn.test/file">Network path</a>
        <a href="?q=1&amp;page=2#top">Query</a>
        <a href="./z">Duplicate Z again</a>
    """
    _, links = parse_html(html, PAGE)
    assert links == [
        "https://example.test/docs/z",
        "https://example.test/a",
        "http://other.test/path",
        "https://cdn.test/file",
        f"{PAGE}?q=1&page=2#top",
    ]


@pytest.mark.parametrize(
    "href",
    [
        "",
        "  \t",
        "mailto:user@example.test",
        "tel:123",
        "javascript:void(0)",
        "ftp://files.test",
        "data:text/plain,hello",
        "https://",
        "http://[invalid",
        "https://bad host.test",
        "https://example.test:99999",
        "//",
    ],
)
def test_ignored_links_do_not_interrupt_extraction(href):
    html = f'<a>Missing</a><a href="{href}">Skip</a><a href="/ok">OK</a>'
    assert parse_html(html, PAGE)[1] == ["https://example.test/ok"]


def test_fetch_html_returns_final_url_and_checks_status(http_get):
    http_get.return_value = Mock(text="<title>Done</title>", url=PAGE)
    original = "http://old.test/start"

    assert WebInfoExtractor(original).fetch_html() == ("<title>Done</title>", PAGE)
    http_get.assert_called_once_with(original, timeout=10)
    http_get.return_value.raise_for_status.assert_called_once_with()


def test_extractor_uses_final_url_and_preserves_first_appearance(http_get):
    html = """
        <title>  Help &amp; support </title>
        <a href="z">Z</a>
        <a href="mailto:help@example.test">Email</a>
        <a href="/a">A</a>
        <a href="https://example.test/docs/z">Z again</a>
    """
    http_get.return_value = Mock(text=html, url=PAGE)
    extractor = WebInfoExtractor("http://old.test/start")

    assert extractor.extract() == (
        "Help & support",
        ["https://example.test/docs/z", "https://example.test/a"],
    )
    http_get.assert_called_once_with("http://old.test/start", timeout=10)


@pytest.mark.parametrize("heading", ["", "<title>  </title>"])
def test_extractor_returns_empty_title_and_keeps_links(heading, http_get):
    html = heading + '<a href="guide">Guide</a>'
    http_get.return_value = Mock(text=html, url=PAGE)

    assert WebInfoExtractor(PAGE).extract() == ("", ["https://example.test/docs/guide"])


def test_extractor_rejects_invalid_url_without_fetching(http_get):
    with pytest.raises(ValueError, match="HTTP or HTTPS"):
        WebInfoExtractor("ftp://files.test").extract()
    http_get.assert_not_called()


def test_extractor_checks_status_before_parsing(http_get):
    response = Mock(text="<title>Error page</title>", url=PAGE)
    response.raise_for_status.side_effect = requests.HTTPError("503 unavailable")
    http_get.return_value = response

    with pytest.raises(requests.HTTPError, match="503"):
        WebInfoExtractor(PAGE).extract()


@pytest.mark.parametrize("error", [requests.Timeout, requests.ConnectionError])
def test_extractor_propagates_network_errors(error, http_get):
    http_get.side_effect = error("request failed")

    with pytest.raises(error, match="request failed"):
        WebInfoExtractor(PAGE).extract()


def test_cli_resolves_links_after_redirect(monkeypatch, http_get, capsys):
    html = """
        <title>Guide</title>
        <a href="z">Z</a><a href="/a">A</a><a href="./z">Z</a>
    """
    http_get.return_value = Mock(text=html, url=PAGE)

    assert run_cli(monkeypatch, "http://old.test/start") == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "Title: Guide\nLinks: 2\n"
        "- https://example.test/docs/z\n"
        "- https://example.test/a\n"
    )


def test_cli_empty_page(monkeypatch, http_get, capsys):
    http_get.return_value = Mock(text="", url=PAGE)
    assert run_cli(monkeypatch, PAGE) == 0
    assert capsys.readouterr() == ("Title: \nLinks: 0\n", "")


def test_cli_keeps_each_url_on_one_line(monkeypatch, http_get, capsys):
    html = '<a href="https://other.test/long&#10;path">Wrapped URL</a>'
    http_get.return_value = Mock(text=html, url=PAGE)
    assert run_cli(monkeypatch, PAGE) == 0
    assert (
        capsys.readouterr().out == "Title: \nLinks: 1\n- https://other.test/longpath\n"
    )


@pytest.mark.parametrize(
    "url",
    [
        "",
        "no-scheme",
        "ftp://files.test",
        "http:///path",
        "https://[bad",
        "http://host:abc",
    ],
)
def test_cli_rejects_invalid_url_before_request(url, monkeypatch, http_get, capsys):
    assert run_cli(monkeypatch, url) == 1
    http_get.assert_not_called()
    assert capsys.readouterr() == (
        "",
        "Error: Expected an absolute HTTP or HTTPS URL.\n",
    )


@pytest.mark.parametrize("status", [404, 503])
def test_cli_http_error(status, monkeypatch, http_get, capsys):
    response = requests.Response()
    response.status_code = status
    response.url = PAGE
    http_get.return_value = response

    assert run_cli(monkeypatch, PAGE) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith(f"Error: {status} ")


@pytest.mark.parametrize(
    "error",
    [requests.Timeout("timed out"), requests.ConnectionError("connection refused")],
)
def test_cli_network_error(error, monkeypatch, http_get, capsys):
    http_get.side_effect = error
    assert run_cli(monkeypatch, PAGE) == 1
    assert capsys.readouterr() == ("", f"Error: {error}\n")


@pytest.mark.parametrize("args", [(), (PAGE, PAGE)])
def test_cli_usage_error(args, monkeypatch, http_get, capsys):
    with pytest.raises(SystemExit) as exc:
        run_cli(monkeypatch, *args)
    assert exc.value.code == 2
    http_get.assert_not_called()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "usage:" in captured.err


def test_cli_help(monkeypatch, http_get, capsys):
    with pytest.raises(SystemExit) as exc:
        run_cli(monkeypatch, "--help")
    assert exc.value.code == 0
    http_get.assert_not_called()
    captured = capsys.readouterr()
    assert "usage:" in captured.out
    assert captured.err == ""
