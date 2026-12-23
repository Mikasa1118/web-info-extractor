import sys
from unittest.mock import Mock

import pytest
import requests

from web_info_extractor import fetch_html, main, parse_html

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
        ("<h1>Page heading</h1>", "No title"),
        ("<title></title>", "No title"),
        ("<title> \t\n </title>", "No title"),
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

    assert fetch_html(original) == ("<title>Done</title>", PAGE)
    http_get.assert_called_once_with(original, timeout=10)
    http_get.return_value.raise_for_status.assert_called_once_with()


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
        "Title: Guide\nLinks: 2\nhttps://example.test/docs/z\nhttps://example.test/a\n"
    )


def test_cli_empty_page(monkeypatch, http_get, capsys):
    http_get.return_value = Mock(text="", url=PAGE)
    assert run_cli(monkeypatch, PAGE) == 0
    assert capsys.readouterr() == ("Title: No title\nLinks: 0\n", "")


def test_cli_keeps_each_url_on_one_line(monkeypatch, http_get, capsys):
    html = '<a href="https://other.test/long&#10;path">Wrapped URL</a>'
    http_get.return_value = Mock(text=html, url=PAGE)
    assert run_cli(monkeypatch, PAGE) == 0
    assert (
        capsys.readouterr().out
        == "Title: No title\nLinks: 1\nhttps://other.test/longpath\n"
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
