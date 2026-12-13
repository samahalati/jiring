"""Recipe import: line parsing, JSON-LD reading, the locked-down fetcher and the whole flow."""

import json

import httpx
import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.ashpazi import crawl, services
from apps.ashpazi.ingredient_text import CatalogueItem, normalize, parse_line, parse_lines
from apps.ashpazi.models import Ingredient
from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.exceptions import Conflict, PermissionDenied, ValidationFailed
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db
HOST = "recipes.example.ir"
CAT = [
    CatalogueItem("rice", "برنج ایرانی", "g"),
    CatalogueItem("oil", "روغن مایع", "ml"),
    CatalogueItem("egg", "تخم‌مرغ", "piece"),
    CatalogueItem("lamb", "گوشت گوسفندی (خورشتی)", "g"),
    CatalogueItem("salt", "نمک", "g"),
]


# --- ingredient lines -------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "item", "qty", "approx"),
    [
        ("۲ پیمانه برنج ایرانی", "rice", 500, True),  # a cup of rice is weighed as ~250 g
        ("500 گرم برنج ایرانی", "rice", 500, False),
        ("نیم کیلو گوشت گوسفندی", "lamb", 500, False),
        ("۱/۲ کیلو گوشت گوسفندی خورشتی", "lamb", 500, False),
        ("1 1/2 لیتر روغن مایع", "oil", 1500, False),
        ("۲ قاشق غذاخوری روغن مایع", "oil", 30, False),
        ("۳ عدد تخم مرغ", "egg", 3, False),  # a plain space instead of the ZWNJ still matches
        ("٣ تخم‌مرغ", "egg", 3, False),  # Arabic-Indic digits, no unit word
        ("۱۰۰ سی سی روغن مایع", "oil", 100, False),
    ],
)
def test_parse_line(text, item, qty, approx):
    p = parse_line(text, CAT)
    assert (p.ingredient and p.ingredient.id, p.qty, p.approx) == (item, qty, approx)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("زعفران به مقدار لازم", "no_ingredient"),
        ("نمک به مقدار لازم", "no_quantity"),
        ("۲ عدد برنج ایرانی", "unit_mismatch"),  # pieces of rice make no sense
        ("۲ قاشق چای خوری تخم مرغ", "unit_mismatch"),
    ],
)
def test_unclear_lines_are_not_guessed(text, reason):
    p = parse_line(text, CAT)
    assert (p.qty, p.reason) == (None, reason)


def test_same_ingredient_twice_is_added_up_and_quantity_is_capped():
    lines = parse_lines(["۲۰۰ گرم برنج ایرانی", "۱ کیلو برنج ایرانی", "۹۹۹۹ کیلو نمک"], CAT)
    assert [(p.ingredient.id, p.qty) for p in lines] == [("rice", 1200), ("salt", 1_000_000)]


def test_normalize_unifies_persian_text():
    assert normalize("  ۱۲ كيلو  تخم‌مرغ ") == "12 کیلو تخم مرغ"


# --- reading pages ----------------------------------------------------------------------------
def page(recipe: dict | list, extra="") -> str:
    return f'<html><body>{extra}<script type="application/ld+json">{json.dumps(recipe)}</script></body></html>'


RECIPE = {
    "@context": "https://schema.org",
    "@type": "Recipe",
    "name": "املت گوجه",
    "recipeYield": "۲ نفر",
    "totalTime": "PT1H15M",
    "recipeIngredient": ["۴ عدد تخم مرغ", "۲ قاشق غذاخوری روغن مایع", "<b>نمک</b> به مقدار لازم"],
    "recipeInstructions": [
        {"@type": "HowToStep", "text": "گوجه را نرم کن."},
        {
            "@type": "HowToSection",
            "itemListElement": [{"@type": "HowToStep", "text": "تخم‌مرغ را بشکن."}],
        },
    ],
}


def test_extract_recipe_from_graph_with_steps_and_iso_duration():
    raw = crawl.extract_recipe(crawl.read_page(page({"@graph": [{"@type": "WebSite"}, RECIPE]})))
    assert (raw.title, raw.servings, raw.minutes) == ("املت گوجه", 2, 75)
    assert raw.steps == "گوجه را نرم کن.\nتخم‌مرغ را بشکن."
    assert raw.ingredients[2] == "نمک به مقدار لازم"  # markup stripped


def test_minutes_fall_back_to_prep_plus_cook_and_pages_without_a_recipe_fail():
    node = {**RECIPE, "totalTime": None, "prepTime": "PT10M", "cookTime": "PT20M"}
    assert crawl.extract_recipe(crawl.read_page(page(node))).minutes == 30
    with pytest.raises(crawl.CrawlError):
        crawl.extract_recipe(crawl.read_page(page({"@type": "Article", "name": "x"})))
    with pytest.raises(crawl.CrawlError):
        crawl.extract_recipe(crawl.read_page("<script type='application/ld+json'>{broken</script>"))


def test_candidates_keep_only_on_topic_links_on_allowed_hosts(settings):
    settings.ASHPAZI_CRAWL_HOSTS = [HOST]
    html = f"""
      <a href="/">خانه</a><a href="/about">درباره‌ی ما</a>
      <a href="/r/1">طرز تهیه‌ی قورمه سبزی</a><a href="/r/1#x">قورمه سبزی تکراری</a>
      <a href="https://evil.example/r/2">قورمه سبزی بیرونی</a>
      <a href="http://{HOST}/r/3">قورمه سبزی بدون https</a>
      <a href="/r/4">قورمه سبزی مجلسی</a>"""
    got = crawl.pick_candidates(
        crawl.read_page(html), base=f"https://{HOST}/search?q=x", query="قورمه سبزی"
    )
    assert [c.url for c in got] == [f"https://{HOST}/r/1", f"https://{HOST}/r/4"]


# --- the fetcher ------------------------------------------------------------------------------
@pytest.fixture
def web(settings, monkeypatch):
    """A fake internet: {url: (status, content_type, body) | callable}; everything else is a 404."""
    settings.ASHPAZI_CRAWL_HOSTS = [HOST]
    settings.ASHPAZI_RECIPE_SEARCH_URL = f"https://{HOST}/search?q={{q}}"
    pages: dict[str, tuple] = {}
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        status, kind, body, *extra = pages.get(str(req.url), (404, "text/plain", ""))
        return httpx.Response(
            status, headers={"content-type": kind, **(extra[0] if extra else {})}, content=body
        )

    real = httpx.Client
    monkeypatch.setattr(
        crawl.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw)
    )
    monkeypatch.setattr(
        crawl.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))]
    )
    pages["seen"] = seen  # type: ignore[assignment]
    return pages


def put(web, path, body, *, status=200, kind="text/html; charset=utf-8", **headers):
    web[f"https://{HOST}{path}"] = (status, kind, body, headers)


@pytest.mark.parametrize(
    "url",
    ["http://recipes.example.ir/a", "https://evil.example/a", "https://u:p@recipes.example.ir/a",
     "https://recipes.example.ir:8443/a", "file:///etc/passwd", "ftp://recipes.example.ir/a"],
)  # fmt: skip
def test_only_plain_https_urls_on_listed_hosts_pass(web, url):
    with pytest.raises(crawl.CrawlError):
        crawl.check_url(url)


def test_a_listed_name_that_resolves_to_a_private_address_is_refused(web, monkeypatch):
    monkeypatch.setattr(
        crawl.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("169.254.169.254", 443))]
    )
    with pytest.raises(crawl.CrawlError, match="مجاز"):
        crawl.fetch_page(f"https://{HOST}/r/1")


def test_robots_txt_is_honoured_and_cached(web):
    put(web, "/robots.txt", "User-agent: *\nDisallow: /private", kind="text/plain")
    put(web, "/private/1", page(RECIPE))
    put(web, "/r/1", page(RECIPE))
    with pytest.raises(crawl.CrawlError, match="اجازه"):
        crawl.fetch_page(f"https://{HOST}/private/1")
    assert crawl.read_recipe(f"https://{HOST}/r/1").title == "املت گوجه"
    assert web["seen"].count(f"https://{HOST}/robots.txt") == 1


def test_redirects_are_followed_only_to_allowed_hosts(web):
    put(web, "/a", "", status=302, location=f"https://{HOST}/b")
    put(web, "/b", page(RECIPE))
    put(web, "/evil", "", status=302, location="https://evil.example/x")
    put(web, "/loop", "", status=302, location=f"https://{HOST}/loop")
    assert crawl.read_recipe(f"https://{HOST}/a").title == "املت گوجه"
    for path in ("/evil", "/loop"):
        with pytest.raises(crawl.CrawlError):
            crawl.fetch_page(f"https://{HOST}{path}")


def test_oversized_and_non_html_responses_are_refused(web):
    put(web, "/big", "x" * (crawl.MAX_BYTES + 1))
    put(web, "/img", "GIF89a", kind="image/gif")
    put(web, "/err", "", status=503)
    for path in ("/big", "/img", "/err"):
        with pytest.raises(crawl.CrawlError):
            crawl.fetch_page(f"https://{HOST}{path}")


# --- the flow ---------------------------------------------------------------------------------
@pytest.fixture
def team(user):
    circle = circles.create_circle(owner=user, name="خانه")
    viewer = Membership.objects.create(
        circle=circle, user=UserFactory(), role=Membership.Role.VIEWER
    )
    return {"owner": Membership.objects.get(circle=circle, user=user), "viewer": viewer}


@pytest.fixture
def ask(django_capture_on_commit_callbacks):
    """request_import, then let the on-commit Celery dispatch run (eagerly) and reload the row."""

    def go(member, **kw):
        with django_capture_on_commit_callbacks(execute=True):
            job = services.request_import(member, **kw)
        job.refresh_from_db()
        return job

    return go


@pytest.fixture
def catalogue(db):
    for name, unit, pack in [("تخم‌مرغ", "piece", 1), ("روغن مایع", "ml", 1000), ("نمک", "g", 1000)]:
        Ingredient.objects.create(name=name, unit=unit, pack_qty=pack)


def test_import_by_link_builds_a_reviewable_draft(web, team, catalogue, ask):
    put(web, "/r/1", page(RECIPE))
    job = ask(team["owner"], url=f"https://{HOST}/r/1")
    assert job.status == "ready"
    d = job.draft
    assert (d["title"], d["base_servings"], d["minutes"]) == ("املت گوجه", 2, 75)
    assert {(ln["name"], ln["qty"]) for ln in d["lines"]} == {("تخم‌مرغ", 4), ("روغن مایع", 30)}
    assert d["unmatched"] == [{"text": "نمک به مقدار لازم", "reason": "no_quantity"}]


def test_import_by_name_lists_links_then_the_chosen_one_is_read(web, team, catalogue, ask):
    put(
        web,
        "/search?q=%D8%A7%D9%85%D9%84%D8%AA",
        '<a href="/r/1">دستور املت گوجه</a><a href="/x">خانه</a>',
    )
    put(web, "/r/1", page(RECIPE))
    found = ask(team["owner"], query="املت")
    assert [c["url"] for c in found.candidates] == [f"https://{HOST}/r/1"]
    picked = ask(team["owner"], url=found.candidates[0]["url"])
    assert picked.status == "ready" and picked.draft["title"] == "املت گوجه"


def test_failures_are_stored_for_the_user_not_raised(web, team, catalogue, ask):
    put(web, "/r/none", "<html>no recipe</html>")
    put(web, "/search?q=zzz", "<a href='/'>home</a>")
    bad = ask(team["owner"], url=f"https://{HOST}/r/none")
    assert (bad.status, bad.error.startswith("دستور پختی")) == ("failed", True)
    nothing = ask(team["owner"], query="zzz")
    assert (nothing.status, nothing.error) == ("failed", "چیزی پیدا نشد؛ اسم دیگری امتحان کن")


def test_rules_of_requesting(web, team, settings):
    with pytest.raises(PermissionDenied):
        services.request_import(team["viewer"], query="املت")
    for kwargs in ({}, {"query": "a", "url": f"https://{HOST}/r"}):
        with pytest.raises(ValidationFailed):
            services.request_import(team["owner"], **kwargs)
    with pytest.raises(crawl.CrawlError):
        services.request_import(team["owner"], url="https://evil.example/r")
    settings.ASHPAZI_RECIPE_SEARCH_URL = ""
    with pytest.raises(Conflict):
        services.request_import(team["owner"], query="املت")
    settings.ASHPAZI_CRAWL_HOSTS = []
    with pytest.raises(Conflict):
        services.request_import(team["owner"], url=f"https://{HOST}/r")


def test_hourly_limit(web, team, monkeypatch):
    monkeypatch.setattr(services, "IMPORTS_PER_HOUR", 2)
    for _ in range(2):
        services.request_import(team["owner"], url=f"https://{HOST}/r")
    with pytest.raises(services.RateLimited):
        services.request_import(team["owner"], url=f"https://{HOST}/r")


def test_api_roundtrip_and_circle_isolation(
    web, team, catalogue, user, django_capture_on_commit_callbacks
):
    put(web, "/r/1", page(RECIPE))
    c = APIClient()
    c.force_authenticate(user)
    cid = team["owner"].circle_id
    assert c.get(reverse("recipe-import-list", args=[cid])).json() == {
        "enabled": True,
        "can_search": True,
    }
    with django_capture_on_commit_callbacks(execute=True):
        r = c.post(
            reverse("recipe-import-list", args=[cid]), {"url": f"https://{HOST}/r/1"}, format="json"
        )
    assert r.status_code == 202
    got = c.get(reverse("recipe-import", args=[cid, r.json()["id"]])).json()
    assert got["status"] == "ready" and got["draft"]["lines"][0]["approx"] is False
    assert c.post(reverse("recipe-import-list", args=[cid]), {}, format="json").status_code == 422
    other = APIClient()
    other.force_authenticate(UserFactory())
    assert other.get(reverse("recipe-import", args=[cid, r.json()["id"]])).status_code in (403, 404)
