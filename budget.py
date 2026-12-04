MAX_AMOUNT_CENTS = 2_147_483_647


def build_spending_plan(wishes, budget_cents):
    if isinstance(budget_cents, bool) or not isinstance(budget_cents, int):
        raise ValueError("budget_cents must be an integer")
    if budget_cents < 0 or budget_cents > MAX_AMOUNT_CENTS:
        raise ValueError("budget_cents is outside the supported range")

    ordered_wishes = sorted(
        wishes,
        key=lambda wish: (int(wish["priority"]), wish.get("created_at") or ""),
    )
    included = []
    skipped = []
    remaining_cents = budget_cents

    for wish in ordered_wishes:
        price_cents = wish.get("price_cents")
        if isinstance(price_cents, bool) or not isinstance(price_cents, int):
            raise ValueError("wish prices must be integers")
        if price_cents < 0 or price_cents > MAX_AMOUNT_CENTS:
            raise ValueError("wish price is outside the supported range")

        if price_cents <= remaining_cents:
            included.append(wish)
            remaining_cents -= price_cents
        else:
            skipped.append(wish)

    return {
        "included": included,
        "skipped": skipped,
        "budget_cents": budget_cents,
        "planned_cents": budget_cents - remaining_cents,
        "remaining_cents": remaining_cents,
    }
