import argparse
import sys
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup


def is_http_url(url: str) -> bool:
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        # Accessing port also checks for non-numeric or out-of-range values.
        return (
            parts.scheme in {"http", "https"}
            and bool(host)
            and not any(char.isspace() for char in host)
            and parts.port != 0
        )
    except ValueError:
        return False


class WebInfoExtractor:
    """Retrieve a page and extract its title and ordered links."""

    def __init__(self, url: str) -> None:
        self.url = url

    def fetch_html(self) -> tuple[str, str]:
        if not is_http_url(self.url):
            raise ValueError("Expected an absolute HTTP or HTTPS URL.")

        response = requests.get(self.url, timeout=10)
        response.raise_for_status()
        return response.text, response.url

    def extract(self) -> tuple[str, list[str]]:
        html, final_url = self.fetch_html()
        return parse_html(html, final_url)


def parse_html(html: str, base_url: str) -> tuple[str, list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    title = " ".join(title.split())

    links: dict[str, None] = {}
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if not href:
            continue

        try:
            parts = urlsplit(href)
            if (parts.scheme or href.startswith("//")) and not parts.netloc:
                continue
            absolute_url = parts.geturl() if parts.scheme else urljoin(base_url, href)
        except ValueError:
            continue

        if is_http_url(absolute_url):
            links[absolute_url] = None

    return title, list(links)


def main() -> int:
    parser = argparse.ArgumentParser(description="Print a page title and unique links.")
    parser.add_argument("url", help="HTTP or HTTPS URL to fetch")
    args = parser.parse_args()

    try:
        title, links = WebInfoExtractor(args.url).extract()
    except (requests.RequestException, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Title: {title}")
    print(f"Links: {len(links)}")
    for link in links:
        print(f"- {link}")
    return 0
