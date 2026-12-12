import datetime as dt

import pytest
from django.core.management import call_command
from django.urls import reverse
from rest_framework.test import APIClient

from apps.ashpazi import costing, providers, selectors, services
from apps.ashpazi.models import Ingredient, MealPlanEntry, Price, Purchase, Recipe
from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.events import dispatch_pending
from apps.core.exceptions import Conflict, PermissionDenied, ValidationFailed
from apps.ledger import selectors as ledger
from apps.notifications.models import Notification
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db
R = Membership.Role
DAY = dt.date(2026, 3, 21)


@pytest.fixture
def team(user):
    circle = circles.create_circle(owner=user, name="خانه")
    make = lambda role: Membership.objects.create(circle=circle, user=UserFactory(), role=role)  # noqa: E731
    return {
        "owner": Membership.objects.get(circle=circle, user=user),
        "member": make(R.MEMBER),
        "viewer": make(R.VIEWER),
    }


@pytest.fixture
def food(db):
    """rice 200k/kg, egg 6k each; today's price is the newest row."""
    rice = Ingredient.objects.create(name="برنج", unit="g", pack_qty=1000)
    egg = Ingredient.objects.create(name="تخم‌مرغ", unit="piece", pack_qty=1)
    Price.objects.create(
        ingredient=rice, rials=1_900_000, recorded_at=dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
    )
    Price.objects.create(ingredient=rice, rials=2_000_000)
    Price.objects.create(ingredient=egg, rials=60_000)
    return {"rice": rice, "egg": egg}


@pytest.fixture
def recipe(team, food) -> Recipe:
    return services.save_recipe(
        team["owner"], title="املت", base_servings=2, minutes=10, steps="",
        lines=[{"ingredient": food["egg"].pk, "qty": 4}, {"ingredient": food["rice"].pk, "qty": 300}],
    )  # fmt: skip


def test_costing_scales_up_and_rounds_once() -> None:
    assert costing.scale_qty(250, 4, 5) == 313  # 312.5 -> never buy too little
    assert costing.line_cost(300, 2_000_000, 1000) == 600_000
    assert costing.line_cost(1, 3, 2) == 2  # half-up
    lines = [
        costing.Line("a", "برنج", "g", 400, 1000, 2_000_000),
        costing.Line("b", "نمک", "g", 5, 1000, None),
    ]
    c = costing.cost_recipe(lines, 4, 6)
    assert c.total == 1_200_000 and c.per_serving == 200_000 and c.missing == ["نمک"]


def test_today_price_is_the_newest_and_trend_uses_history(food) -> None:
    rice = selectors.ingredients().get(name="برنج")
    assert rice.price == 2_000_000 and rice.price_30d == 1_900_000
    assert selectors.ingredients().get(name="تخم‌مرغ").price_30d is None


def test_recipe_cost_follows_todays_prices(team, recipe, food) -> None:
    c = selectors.costed(selectors.get_recipe(team["owner"].circle, recipe.pk))
    assert c.total == 4 * 60_000 + 600_000 and c.per_serving == 420_000
    Price.objects.create(ingredient=food["egg"], rials=100_000)  # eggs get dearer
    c2 = selectors.costed(selectors.get_recipe(team["owner"].circle, recipe.pk))
    assert c2.total == 4 * 100_000 + 600_000


def test_recipe_list_is_cheapest_first_and_budget_filterable(team, recipe, food) -> None:
    services.save_recipe(
        team["owner"],
        title="نان و تخم‌مرغ",
        base_servings=1,
        minutes=5,
        steps="",
        lines=[{"ingredient": food["egg"].pk, "qty": 2}],
    )
    rows = selectors.recipes(team["owner"].circle)
    assert [r.title for r, _ in rows] == ["نان و تخم‌مرغ", "املت"]
    assert [
        r.title for r, _ in selectors.recipes(team["owner"].circle, max_per_serving=200_000)
    ] == ["نان و تخم‌مرغ"]
    assert [r.title for r, _ in selectors.recipes(team["owner"].circle, q="املت")] == ["املت"]


def test_recipe_validation_and_permissions(team, food) -> None:
    line = {"ingredient": food["egg"].pk, "qty": 1}
    with pytest.raises(ValidationFailed):
        services.save_recipe(
            team["owner"], title="x", base_servings=1, minutes=1, steps="", lines=[]
        )
    with pytest.raises(ValidationFailed):
        services.save_recipe(
            team["owner"], title="x", base_servings=1, minutes=1, steps="", lines=[line, line]
        )
    with pytest.raises(PermissionDenied):
        services.save_recipe(
            team["viewer"], title="x", base_servings=1, minutes=1, steps="", lines=[line]
        )


def test_public_recipes_are_visible_but_read_only(team, food) -> None:
    public = Recipe.objects.create(circle=None, title="عمومی")
    assert selectors.get_recipe(team["owner"].circle, public.pk) == public
    with pytest.raises(Conflict):
        services.save_recipe(
            team["owner"],
            instance=public,
            title="x",
            base_servings=1,
            minutes=1,
            steps="",
            lines=[{"ingredient": food["egg"].pk, "qty": 1}],
        )
    with pytest.raises(Conflict):
        services.delete_recipe(team["owner"], public)


def test_circles_do_not_see_each_others_recipes(team, recipe, django_user_model) -> None:
    other = circles.create_circle(owner=UserFactory(), name="دیگران")
    assert recipe not in [r for r, _ in selectors.recipes(other)]


def test_planning_a_slot_twice_replaces_it(team, recipe) -> None:
    services.plan_meal(team["member"], day=DAY, meal="dinner", recipe=recipe, servings=2)
    entry = services.plan_meal(team["member"], day=DAY, meal="dinner", recipe=recipe, servings=6)
    assert MealPlanEntry.objects.count() == 1 and entry.servings == 6
    with pytest.raises(PermissionDenied):
        services.plan_meal(team["viewer"], day=DAY, meal="lunch", recipe=recipe, servings=2)


def test_shopping_list_sums_before_rounding_and_books_one_expense(team, recipe) -> None:
    c = team["owner"].circle
    services.plan_meal(team["owner"], day=DAY, meal="lunch", recipe=recipe, servings=2)
    services.plan_meal(team["owner"], day=DAY, meal="dinner", recipe=recipe, servings=3)
    rows = {r["name"]: r for r in selectors.shopping_list(c, DAY, DAY)["rows"]}
    assert rows["تخم‌مرغ"]["qty"] == 4 + 6 and rows["برنج"]["qty"] == 300 + 450  # 300*3/2 = 450
    total = selectors.shopping_list(c, DAY, DAY)["total"]

    purchase = services.buy_groceries(team["member"], start=DAY, end=DAY)
    assert purchase.amount == total == ledger.spent_with_tag(c, purchase.tag)
    assert purchase.expense.shares.count() == 3  # whole circle
    with pytest.raises(Conflict):
        services.buy_groceries(team["owner"], start=DAY, end=DAY)
    assert (
        Purchase.objects.count() == 1
        and selectors.shopping_list(c, DAY, DAY)["purchase"] == purchase
    )

    dispatch_pending()
    assert Notification.objects.filter(user=team["owner"].user, kind="groceries_bought").exists()
    assert not Notification.objects.filter(
        user=team["member"].user, kind="groceries_bought"
    ).exists()


def test_buying_needs_a_plan_a_sane_range_and_a_real_amount(team, recipe) -> None:
    with pytest.raises(ValidationFailed):
        services.buy_groceries(team["owner"], start=DAY, end=DAY)  # nothing planned
    services.plan_meal(team["owner"], day=DAY, meal="lunch", recipe=recipe, servings=2)
    with pytest.raises(ValidationFailed):
        services.buy_groceries(team["owner"], start=DAY, end=DAY - dt.timedelta(days=1))
    with pytest.raises(ValidationFailed):
        services.buy_groceries(team["owner"], start=DAY, end=DAY + dt.timedelta(days=90))
    with pytest.raises(ValidationFailed):
        services.buy_groceries(team["owner"], start=DAY, end=DAY, amount=0)
    assert (
        services.buy_groceries(team["owner"], start=DAY, end=DAY, amount=777_000).amount == 777_000
    )  # actual receipt


def test_record_prices_appends_only_changes(food) -> None:
    n = services.record_prices({"برنج": 2_000_000, "تخم‌مرغ": 70_000, "ناشناس": 5}, source="feed")
    assert n == 1  # rice unchanged, unknown ignored
    assert selectors.ingredients().get(name="تخم‌مرغ").price == 70_000
    assert services.record_prices({"تخم‌مرغ": 70_000}, source="feed") == 0  # idempotent


def test_json_feed_provider_and_task(food, tmp_path, settings) -> None:
    from apps.ashpazi.tasks import refresh_prices

    feed = tmp_path / "prices.json"
    feed.write_text('{"برنج": 2100000, "تخم‌مرغ": -5, "نمک": "x"}', encoding="utf-8")
    assert providers.JsonFeedProvider(str(feed)).fetch() == {"برنج": 2_100_000}
    assert refresh_prices() == 0  # no feed configured -> no-op
    settings.ASHPAZI_PRICE_FEED = str(feed)
    assert refresh_prices() == 1


def test_seed_commands_are_idempotent_and_prices_make_sense() -> None:
    call_command("seed_ashpazi")
    call_command("seed_ashpazi")
    assert Ingredient.objects.count() == 26 and Recipe.objects.filter(circle=None).count() == 8
    assert not [i for i in selectors.ingredients() if i.price is None or i.price_30d is None]


def test_seed_can_plan_dinners_for_a_circle(team) -> None:
    call_command("seed_ashpazi", plan_circle=team["owner"].circle.name)
    plan = selectors.plan(
        team["owner"].circle, dt.date.today(), dt.date.today() + dt.timedelta(days=2)
    )
    assert [e.recipe.title for e, _ in plan] == ["کوکو سبزی", "قورمه‌سبزی", "املت گوجه"]


def test_api_roundtrip(team, food) -> None:
    client = APIClient()
    client.force_authenticate(team["member"].user)
    cid = team["owner"].circle_id
    assert len(client.get(reverse("ingredient-list"), {"q": "برنج"}).data) == 1

    body = {
        "title": "پلو",
        "base_servings": 4,
        "minutes": 40,
        "steps": "بپز",
        "lines": [{"ingredient": str(food["rice"].pk), "qty": 400}],
    }
    res = client.post(reverse("recipe-list", args=[cid]), body, format="json")
    assert (
        res.status_code == 201
        and res.data["per_serving"] == 200_000
        and res.data["is_public"] is False
    )
    rid = res.data["id"]
    scaled = client.get(reverse("recipe-detail", args=[cid, rid]), {"servings": 8}).data
    assert scaled["total"] == 1_600_000 and scaled["lines"][0]["qty"] == 800
    assert (
        client.get(reverse("recipe-detail", args=[cid, rid]), {"servings": "x"}).status_code == 422
    )
    assert client.get(reverse("recipe-list", args=[cid]), {"max_per_serving": 1}).data == []

    entry = client.put(
        reverse("meal-plan", args=[cid]),
        {"day": "2026-03-21", "meal": "dinner", "recipe": rid, "servings": 4},
        format="json",
    )
    assert entry.status_code == 200 and entry.data["total"] == 800_000
    plan = client.get(
        reverse("meal-plan", args=[cid]), {"start": "2026-03-21", "end": "2026-03-27"}
    ).data
    assert [p["title"] for p in plan] == ["پلو"]
    shop = client.get(
        reverse("shopping", args=[cid]), {"start": "2026-03-21", "end": "2026-03-27"}
    ).data
    assert shop["total"] == 800_000 and shop["purchase"] is None
    bought = client.post(
        reverse("shopping", args=[cid]), {"start": "2026-03-21", "end": "2026-03-27"}, format="json"
    )
    assert bought.status_code == 201 and bought.data["amount"] == 800_000
    assert (
        client.post(
            reverse("shopping", args=[cid]),
            {"start": "2026-03-21", "end": "2026-03-27"},
            format="json",
        ).status_code
        == 409
    )
    assert (
        client.delete(reverse("meal-plan-entry", args=[cid, entry.data["id"]])).status_code == 204
    )
    assert client.delete(reverse("recipe-detail", args=[cid, rid])).status_code == 204


def test_viewer_reads_but_cannot_write_and_outsiders_see_nothing(team, recipe) -> None:
    viewer = APIClient()
    viewer.force_authenticate(team["viewer"].user)
    cid = team["owner"].circle_id
    assert viewer.get(reverse("recipe-list", args=[cid])).status_code == 200
    put = {"day": "2026-03-21", "meal": "dinner", "recipe": str(recipe.pk), "servings": 2}
    assert viewer.put(reverse("meal-plan", args=[cid]), put, format="json").status_code == 403
    outsider = APIClient()
    outsider.force_authenticate(UserFactory())
    assert outsider.get(reverse("recipe-list", args=[cid])).status_code == 404


def test_shopping_query_count_is_constant(team, recipe, django_assert_max_num_queries) -> None:
    for i in range(6):
        services.plan_meal(
            team["owner"], day=DAY + dt.timedelta(days=i), meal="dinner", recipe=recipe, servings=4
        )
    with django_assert_max_num_queries(8):
        selectors.shopping_list(team["owner"].circle, DAY, DAY + dt.timedelta(days=6))


# --- pantry & "what can I make" ---------------------------------------------------------------
from apps.ashpazi import matching  # noqa: E402
from apps.ashpazi.models import PantryItem  # noqa: E402


def _have(team, food, member="owner", **qty):
    for key, (q, kw) in qty.items():
        services.set_pantry_item(team[member], ingredient=food[key], qty=q, **kw)


def test_matching_is_pure_and_quantities_matter() -> None:
    lines = [
        costing.Line("rice", "برنج", "g", 400, 1000, 2_000_000),
        costing.Line("egg", "تخم‌مرغ", "piece", 4, 1, 60_000),
    ]
    full = matching.match_recipe(lines, 4, 4, {"rice": 400, "egg": 4}, {})
    assert full.status == "ready" and full.missing == []
    short = matching.match_recipe(
        lines, 4, 4, {"rice": 200, "egg": 4}, {}
    )  # 200 g does not cover 400 g
    assert short.status == "almost" and [(m.name, m.qty, m.cost) for m in short.missing] == [
        ("برنج", 200, 400_000)
    ]
    assert (
        matching.match_recipe(lines, 4, 8, {"rice": 400, "egg": 8}, {}).missing[0].qty == 400
    )  # scaling
    far = matching.match_recipe(
        [costing.Line(str(i), f"x{i}", "g", 1, 1, 1) for i in range(5)], 1, 1, {}, {}
    )
    assert far.status == "far"
    assert matching.match_recipe(
        lines, 4, 4, {"rice": 400, "egg": 4}, {"egg": 2}
    ).uses_expiring == ["تخم‌مرغ"]


def test_personal_vs_circle_pantry_and_ranking(team, food, recipe) -> None:
    # recipe "املت" (base 2): 4 eggs + 300 g rice
    services.set_pantry_item(team["owner"], ingredient=food["egg"], qty=4)
    services.set_pantry_item(team["member"], ingredient=food["rice"], qty=500, shared=True)
    services.set_pantry_item(
        team["member"], ingredient=food["egg"], qty=10, shared=False
    )  # private
    c = team["owner"].circle

    mine = selectors.what_can_i_make(c, team["owner"], scope="mine")[0]
    assert mine[0] == recipe and [m.name for m in mine[1].missing] == ["برنج"]
    shared = selectors.what_can_i_make(c, team["owner"], scope="circle")[0]
    assert (
        shared[1].status == "ready"
    )  # rice from the member + eggs from the owner; the private eggs are not counted
    members_own = selectors.what_can_i_make(c, team["member"], scope="mine")[0]
    assert members_own[1].status == "ready"  # my private eggs do count for *me*


def test_expired_items_are_not_stock_and_expiring_ones_rank_first(team, food, recipe) -> None:
    today = dt.date.today()
    services.save_recipe(
        team["owner"],
        title="فقط تخم",
        base_servings=2,
        minutes=5,
        steps="",
        lines=[{"ingredient": food["egg"].pk, "qty": 4}],
    )
    services.set_pantry_item(
        team["owner"], ingredient=food["egg"], qty=4, expires_on=today + dt.timedelta(days=2)
    )
    services.set_pantry_item(
        team["owner"], ingredient=food["rice"], qty=300, expires_on=today + dt.timedelta(days=30)
    )
    ready = selectors.what_can_i_make(team["owner"].circle, team["owner"], scope="mine")
    assert [r.title for r, m, _ in ready if m.status == "ready"] == [
        "املت",
        "فقط تخم",
    ]  # tie: both use the expiring eggs, then by title
    assert ready[0][1].uses_expiring == ["تخم‌مرغ"]  # the recipe that saves the eggs wins ties

    PantryItem.objects.filter(owner=team["owner"], ingredient=food["egg"]).update(
        expires_on=today - dt.timedelta(days=1)
    )
    after = {
        r.title: m
        for r, m, _ in selectors.what_can_i_make(team["owner"].circle, team["owner"], scope="mine")
    }
    assert (
        after["فقط تخم"].status == "almost" and after["املت"].status == "almost"
    )  # expired eggs no longer count


def test_max_missing_filters_the_list(team, food, recipe) -> None:
    c = team["owner"].circle
    assert selectors.what_can_i_make(c, team["owner"], scope="mine", max_missing=0) == []
    assert len(selectors.what_can_i_make(c, team["owner"], scope="mine", max_missing=2)) == 1


def test_shopping_list_subtracts_the_shared_pantry(team, food, recipe) -> None:
    c = team["owner"].circle
    services.plan_meal(
        team["owner"], day=DAY, meal="dinner", recipe=recipe, servings=2
    )  # 4 eggs + 300 g rice
    services.set_pantry_item(team["member"], ingredient=food["rice"], qty=1000)
    services.set_pantry_item(
        team["viewer"].__class__.objects.get(pk=team["member"].pk),
        ingredient=food["egg"],
        qty=3,
        shared=False,
    )  # private: ignored
    listing = selectors.shopping_list(c, DAY, DAY)
    assert listing["covered"] == ["برنج"] and [
        (r["name"], r["need"], r["have"], r["qty"]) for r in listing["rows"]
    ] == [("تخم‌مرغ", 4, 0, 4)]
    assert listing["total"] == 4 * 60_000
    # everything covered -> a clear "nothing to buy" instead of an empty purchase
    services.set_pantry_item(team["owner"], ingredient=food["egg"], qty=4)
    with pytest.raises(ValidationFailed) as err:
        services.buy_groceries(team["owner"], start=DAY, end=DAY)
    assert err.value.code == "nothing_to_buy"


def test_pantry_rules(team, food) -> None:
    item = services.set_pantry_item(team["member"], ingredient=food["egg"], qty=6)
    again = services.set_pantry_item(
        team["member"], ingredient=food["egg"], qty=2
    )  # upsert, not a second row
    assert item.pk == again.pk and PantryItem.objects.count() == 1 and again.qty == 2
    with pytest.raises(PermissionDenied):
        services.remove_pantry_item(team["owner"], again)  # only the owner of the item
    with pytest.raises(PermissionDenied):
        services.set_pantry_item(team["viewer"], ingredient=food["egg"], qty=1)
    with pytest.raises(ValidationFailed):
        services.set_pantry_item(team["owner"], ingredient=food["egg"], qty=0)
    services.remove_pantry_item(team["member"], again)
    assert not PantryItem.objects.exists()


def test_pantry_api(team, food, recipe) -> None:
    client = APIClient()
    client.force_authenticate(team["member"].user)
    cid = team["owner"].circle_id
    put = client.put(
        reverse("pantry", args=[cid]),
        {"ingredient": str(food["egg"].pk), "qty": 4, "shared": True},
        format="json",
    )
    assert put.status_code == 200 and put.data["name"] == "تخم‌مرغ"
    assert [
        i["qty"] for i in client.get(reverse("pantry", args=[cid]), {"scope": "circle"}).data
    ] == [4]
    assert client.get(reverse("pantry", args=[cid]), {"scope": "nope"}).status_code == 422
    match = client.get(
        reverse("what-can-i-make", args=[cid]), {"scope": "mine", "max_missing": 2}
    ).data
    assert (
        match[0]["title"] == "املت"
        and match[0]["status"] == "almost"
        and match[0]["missing"][0]["name"] == "برنج"
    )
    # someone else's item: not deletable by me, invisible from another circle
    owner = APIClient()
    owner.force_authenticate(team["owner"].user)
    assert owner.delete(reverse("pantry-item", args=[cid, put.data["id"]])).status_code == 403
    outsider = APIClient()
    outsider.force_authenticate(UserFactory())
    assert outsider.get(reverse("pantry", args=[cid])).status_code == 404
    assert client.delete(reverse("pantry-item", args=[cid, put.data["id"]])).status_code == 204


# --- cooking and stocking up --------------------------------------------------------------------
def _plan_omelette(team, recipe, servings=2):
    return services.plan_meal(
        team["owner"], day=DAY, meal="dinner", recipe=recipe, servings=servings
    )  # 4 eggs + 300 g rice at 2 servings


def _qty(food, key):
    from apps.ashpazi.models import PantryItem

    return sum(PantryItem.objects.filter(ingredient=food[key]).values_list("qty", flat=True))


def test_cooking_deducts_soonest_expiry_first_and_only_once(team, food, recipe) -> None:
    today = dt.date.today()
    soon, later = today + dt.timedelta(days=60), today + dt.timedelta(days=90)
    services.set_pantry_item(team["owner"], ingredient=food["rice"], qty=200, expires_on=soon)
    services.set_pantry_item(team["member"], ingredient=food["rice"], qty=500, expires_on=later)
    services.set_pantry_item(team["owner"], ingredient=food["egg"], qty=6)
    entry = _plan_omelette(team, recipe)

    result = services.mark_cooked(team["member"], entry)
    assert {r["ingredient"]: r["qty"] for r in result["used"]} == {"برنج": 300, "تخم‌مرغ": 4}
    assert result["short"] == []
    assert _qty(food, "rice") == 400 and _qty(food, "egg") == 2
    # the 200 g row that expires first was used up and removed; the later one gave the rest
    assert list(team["owner"].pantry.values_list("ingredient__name", flat=True)) == ["تخم‌مرغ"]
    with pytest.raises(Conflict) as err:
        services.mark_cooked(team["owner"], entry)
    assert err.value.code == "already_cooked" and _qty(food, "rice") == 400


def test_cooking_with_a_short_pantry_reports_the_gap_and_skips_private_and_expired(
    team, food, recipe
) -> None:
    services.set_pantry_item(team["member"], ingredient=food["egg"], qty=3, shared=False)  # private
    services.set_pantry_item(
        team["owner"], ingredient=food["rice"], qty=999, expires_on=dt.date(2000, 1, 1)
    )  # expired
    services.set_pantry_item(team["owner"], ingredient=food["rice"], qty=100)  # replaces the row
    result = services.mark_cooked(team["owner"], _plan_omelette(team, recipe))
    assert {r["ingredient"]: r["qty"] for r in result["used"]} == {"برنج": 100}
    assert {r["ingredient"]: r["qty"] for r in result["short"]} == {"برنج": 200, "تخم‌مرغ": 4}
    assert _qty(food, "egg") == 3  # someone else's private stock is never touched


def test_cooking_needs_edit_rights_and_replanning_a_new_meal_resets_it(team, food, recipe) -> None:
    entry = _plan_omelette(team, recipe)
    with pytest.raises(PermissionDenied):
        services.mark_cooked(team["viewer"], entry)
    services.mark_cooked(team["owner"], entry)
    same = services.plan_meal(team["owner"], day=DAY, meal="dinner", recipe=recipe, servings=2)
    assert same.cooked_at is not None  # same meal again: still cooked, no second deduction
    bigger = services.plan_meal(team["owner"], day=DAY, meal="dinner", recipe=recipe, servings=4)
    assert bigger.cooked_at is None


def test_buying_groceries_stocks_the_buyers_pantry_and_cooking_uses_it_up(
    team, food, recipe
) -> None:
    services.set_pantry_item(team["owner"], ingredient=food["rice"], qty=100)
    entry = _plan_omelette(team, recipe)
    services.buy_groceries(team["member"], start=DAY, end=DAY)  # buys 4 eggs + 200 g rice
    assert _qty(food, "egg") == 4 and _qty(food, "rice") == 300
    assert team["member"].pantry.filter(shared=True).count() == 2
    result = services.mark_cooked(team["owner"], entry)
    assert result["short"] == [] and _qty(food, "egg") == 0 and _qty(food, "rice") == 0


def test_cooked_endpoint_and_flag(team, food, recipe) -> None:
    entry = _plan_omelette(team, recipe)
    services.set_pantry_item(team["owner"], ingredient=food["egg"], qty=4)
    client = APIClient()
    client.force_authenticate(team["owner"].user)
    cid = team["owner"].circle_id
    url = reverse("meal-cooked", args=[cid, entry.pk])
    res = client.post(url)
    assert res.status_code == 200 and res.json()["short"][0]["ingredient"] == "برنج"
    assert client.post(url).json()["error"]["code"] == "already_cooked"
    plan = client.get(reverse("meal-plan", args=[cid]), {"start": DAY, "end": DAY}).json()
    assert plan[0]["cooked"] is True
    other = APIClient()
    other.force_authenticate(UserFactory())
    assert other.post(url).status_code in (403, 404)


def test_cooking_another_circles_or_a_deleted_entry_is_not_found(team, food, recipe) -> None:
    from apps.core.exceptions import NotFound

    entry = _plan_omelette(team, recipe)
    stranger = circles.create_circle(owner=UserFactory(), name="غریبه")
    with pytest.raises(NotFound):
        services.mark_cooked(Membership.objects.get(circle=stranger), entry)
    entry.delete()
    with pytest.raises(NotFound):
        services.mark_cooked(team["owner"], entry)
