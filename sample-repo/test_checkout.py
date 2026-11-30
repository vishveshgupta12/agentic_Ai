from checkout import calculate_total


def test_normal_cart_without_promo_code() -> None:
    assert calculate_total(60.0) == 60.0


def test_save20_applies_to_sixty_dollar_cart() -> None:
    assert calculate_total(60.0, "SAVE20") == 48.0


def test_save20_is_case_insensitive() -> None:
    assert calculate_total(120.0, "save20") == 96.0


def test_save20_does_not_apply_below_fifty_dollars() -> None:
    assert calculate_total(49.99, "SAVE20") == 49.99
