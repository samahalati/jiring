"""Polite, locked-down web reading for recipe import: find recipe links, read one recipe page.

Only https hosts the operator listed in `ASHPAZI_CRAWL_HOSTS` are ever contacted, and every hop of
a redirect is re-checked. Recipes are read from the schema.org `Recipe` JSON-LD that recipe sites
embed for search engines, so no per-site HTML selectors are needed. robots.txt is honoured.
"""

from __future__ import annotations

import ipaddress
import json
import re
import socket
from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
from typing import Any
from urllib.parse import quote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from django.conf import settings
from django.core.cache import cache

from apps.core.exceptions import DomainError

from .ingredient_text import normalize

USER_AGENT = "JiringBot/1.0 (recipe import on request; respects robots.txt)"
MAX_BYTES = 1_500_000
MAX_REDIRECTS = 3
MAX_CANDIDATES = 8
ROBOTS_TTL = 24 * 3600


class CrawlError(DomainError):
    code, http_status = "crawl_failed", 422


def enabled() -> bool:
    return bool(settings.ASHPAZI_CRAWL_HOSTS)


def can_search() -> bool:
    return enabled() and "{q}" in settings.ASHPAZI_RECIPE_SEARCH_URL


def check_url(url: str) -> str:
    """Return the URL if it is a plain https URL on an allowed host, else raise."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or parts.username or parts.port not in (None, 443):
        raise CrawlError("فقط لینک https معمولی پذیرفته می‌شود", code="bad_url")
    if host not in {h.lower() for h in settings.ASHPAZI_CRAWL_HOSTS}:
        raise CrawlError("این سایت در فهرست سایت‌های مجاز نیست", code="host_not_allowed")
    return parts.geturl()


def _require_public(host: str) -> None:
    """Defence in depth: an allowed name must still resolve to public addresses only."""
    try:
        addrs = {a[4][0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError as exc:
        raise CrawlError("سایت پیدا نشد", code="unreachable") from exc
    if not addrs or not all(ipaddress.ip_address(a).is_global for a in addrs):
        raise CrawlError("آدرس سایت مجاز نیست", code="host_not_allowed")


def _get(client: httpx.Client, url: str, *, kinds: tuple[str, ...]) -> str:
    for _ in range(MAX_REDIRECTS + 1):
        url = check_url(url)
        _require_public(urlsplit(url).hostname or "")
        with client.stream("GET", url) as resp:
            if resp.is_redirect:
                url = urljoin(url, resp.headers.get("location", ""))
                continue
            if resp.status_code != 200:
                raise CrawlError(f"سایت جواب نداد ({resp.status_code})", code="bad_status")
            if not any(k in resp.headers.get("content-type", "") for k in kinds):
                raise CrawlError("این لینک صفحه‌ی وب نیست", code="bad_content")
            body = b""
            for chunk in resp.iter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    raise CrawlError("صفحه خیلی بزرگ است", code="too_big")
            return body.decode(resp.encoding or "utf-8", errors="replace")
    raise CrawlError("لینک بیش از حد ریدایرکت می‌شود", code="too_many_redirects")


def _robots_allow(client: httpx.Client, url: str) -> bool:
    parts = urlsplit(url)
    key = f"ashpazi:robots:{parts.hostname}"
    text = cache.get(key)
    if text is None:
        try:
            text = _get(client, f"https://{parts.hostname}/robots.txt", kinds=("text/",))
        except CrawlError:
            text = ""  # no readable robots.txt means nothing is disallowed
        cache.set(key, text, ROBOTS_TTL)
    rp = RobotFileParser()
    rp.parse(text.splitlines())
    return rp.can_fetch(USER_AGENT, url)


def fetch_page(url: str) -> str:
    with httpx.Client(timeout=10, follow_redirects=False, headers={"User-Agent": USER_AGENT}) as c:
        url = check_url(url)
        if not _robots_allow(c, url):
            raise CrawlError("این سایت خواندن خودکار صفحه را اجازه نمی‌دهد", code="robots")
        return _get(c, url, kinds=("text/html", "application/xhtml"))


# --- HTML --------------------------------------------------------------------------------------
@dataclass
class Page:
    jsonld: list[str] = field(default_factory=list)
    links: list[tuple[str, str]] = field(default_factory=list)  # (href, anchor text)


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.page = Page()
        self._ld = False
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self._ld = True
            self.page.jsonld.append("")
        elif tag == "a" and a.get("href"):
            self._href, self._text = a["href"], []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._ld = False
        elif tag == "a" and self._href is not None:
            self.page.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._ld:
            self.page.jsonld[-1] += data
        elif self._href is not None:
            self._text.append(data)


def read_page(html: str) -> Page:
    reader = _Reader()
    reader.feed(html)
    reader.close()
    return reader.page


# --- search ------------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Candidate:
    title: str
    url: str


def pick_candidates(page: Page, *, base: str, query: str) -> list[Candidate]:
    """Result-page links whose text mentions a word of the query: drops menus and footers."""
    words = [w for w in normalize(query).split() if len(w) > 1]
    allowed = {h.lower() for h in settings.ASHPAZI_CRAWL_HOSTS}
    seen = {base}
    out: list[Candidate] = []
    for href, text in page.links:
        url = urljoin(base, href).split("#")[0]
        parts = urlsplit(url)
        if (
            url in seen
            or parts.scheme != "https"
            or (parts.hostname or "").lower() not in allowed
            or parts.path in ("", "/")
            or len(text) < 3
            or not any(w in normalize(text) for w in words)
        ):
            continue
        seen.add(url)
        out.append(Candidate(text[:100], url))
    return out[:MAX_CANDIDATES]


def search(query: str) -> list[Candidate]:
    if not can_search():
        raise CrawlError("جستجوی وب تنظیم نشده است", code="search_disabled")
    url = settings.ASHPAZI_RECIPE_SEARCH_URL.replace("{q}", quote(query.strip(), safe=""))
    return pick_candidates(read_page(fetch_page(url)), base=check_url(url), query=query)


# --- schema.org/Recipe -------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class RawRecipe:
    title: str
    servings: int | None
    minutes: int | None
    steps: str
    ingredients: list[str]


def _nodes(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [n for item in data for n in _nodes(item)]
    if isinstance(data, dict):
        return [data, *_nodes(data.get("@graph", []))]
    return []


def _is_recipe(node: dict[str, Any]) -> bool:
    kind = node.get("@type")
    return "Recipe" in (kind if isinstance(kind, list) else [kind])


def _text(value: Any) -> str:
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", str(value))).split())


def _steps(value: Any) -> list[str]:
    if isinstance(value, str):
        return [s for s in (_text(p) for p in re.split(r"[\r\n]+", value)) if s]
    if isinstance(value, list):
        return [s for v in value for s in _steps(v)]
    if isinstance(value, dict):  # HowToStep {text} or HowToSection {itemListElement}
        return _steps(value.get("text") or value.get("itemListElement") or value.get("name") or "")
    return []


def _first_int(value: Any) -> int | None:
    flat = " ".join(map(str, value)) if isinstance(value, list) else str(value or "")
    m = re.search(r"\d+", normalize(flat))
    return int(m.group()) if m else None


def _minutes(value: Any) -> int | None:
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?", str(value or "").strip())
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0) if m and any(m.groups()) else None


def extract_recipe(page: Page) -> RawRecipe:
    for blob in page.jsonld:
        try:
            nodes = _nodes(json.loads(blob))
        except ValueError:
            continue
        for node in filter(_is_recipe, nodes):
            ingredients = [
                _text(i) for i in node.get("recipeIngredient") or node.get("ingredients") or []
            ]
            if not (title := _text(node.get("name", ""))) or not any(ingredients):
                continue
            total = _minutes(node.get("totalTime"))
            if total is None:
                parts = [_minutes(node.get("prepTime")), _minutes(node.get("cookTime"))]
                total = sum(p or 0 for p in parts) or None
            return RawRecipe(
                title=title,
                servings=_first_int(node.get("recipeYield")),
                minutes=total,
                steps="\n".join(_steps(node.get("recipeInstructions"))),
                ingredients=[i for i in ingredients if i],
            )
    raise CrawlError("دستور پختی در این صفحه پیدا نشد", code="no_recipe")


def read_recipe(url: str) -> RawRecipe:
    return extract_recipe(read_page(fetch_page(url)))
