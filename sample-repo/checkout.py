"""Shopping-cart total calculation used as the RepoOps practice target."""


def calculate_total(subtotal: float, promo_code: str | None = None) -> float:
    """Return the cart total after applying any eligible promotion."""
    # The SAVE20 promotion gives a 20% discount on orders of $50 or more.
    # It should be case‑insensitive.
    if promo_code and promo_code.upper() == "SAVE20" and subtotal >= 50.0:
        return subtotal * 0.8
    return subtotal
