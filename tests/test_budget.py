import pytest

from budget import MAX_AMOUNT_CENTS, build_spending_plan


def make_wish(name, price_cents, priority=2, created_at="2026-01-01T00:00:00Z"):
    return {
        "name": name,
        "price_cents": price_cents,
        "priority": priority,
        "created_at": created_at,
    }


def test_plan_sorts_by_priority_and_date_and_keeps_looking_after_skips():
    wishes = [
        make_wish("Third priority", 300, 3),
        make_wish("First priority, later", 800, 1, "2026-01-02T00:00:00Z"),
        make_wish("Second priority", 400, 2),
        make_wish("First priority, earlier", 700, 1, "2026-01-01T00:00:00Z"),
    ]

    plan = build_spending_plan(wishes, 1000)

    assert [wish["name"] for wish in plan["included"]] == [
        "First priority, earlier",
        "Third priority",
    ]
    assert [wish["name"] for wish in plan["skipped"]] == [
        "First priority, later",
        "Second priority",
    ]
    assert plan["planned_cents"] == 1000
    assert plan["remaining_cents"] == 0


def test_plan_includes_exact_fit_and_free_items():
    plan = build_spending_plan(
        [make_wish("Costs one cent too much", 1001), make_wish("Free", 0, 1)],
        1000,
    )

    assert [wish["name"] for wish in plan["included"]] == ["Free"]
    assert [wish["name"] for wish in plan["skipped"]] == ["Costs one cent too much"]
    assert plan["remaining_cents"] == 1000


def test_zero_budget_includes_only_free_items():
    plan = build_spending_plan([make_wish("Free", 0), make_wish("Paid", 1)], 0)

    assert [wish["name"] for wish in plan["included"]] == ["Free"]
    assert [wish["name"] for wish in plan["skipped"]] == ["Paid"]
    assert plan["planned_cents"] == 0


def test_empty_wishlist_produces_an_empty_plan():
    plan = build_spending_plan([], 5000)

    assert plan["included"] == []
    assert plan["skipped"] == []
    assert plan["planned_cents"] == 0
    assert plan["remaining_cents"] == 5000


@pytest.mark.parametrize("budget_cents", [-1, MAX_AMOUNT_CENTS + 1, 1.5, True])
def test_plan_rejects_invalid_budgets(budget_cents):
    with pytest.raises(ValueError):
        build_spending_plan([], budget_cents)


@pytest.mark.parametrize("price_cents", [-1, MAX_AMOUNT_CENTS + 1, 1.5, True])
def test_plan_rejects_invalid_wish_prices(price_cents):
    with pytest.raises(ValueError):
        build_spending_plan([make_wish("Invalid", price_cents)], 1000)
