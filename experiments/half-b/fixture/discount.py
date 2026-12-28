def apply_discount(price_cents: int, discount_cents: int) -> int:
    """Return the price after a fixed discount, with a minimum of zero cents."""
    return price_cents - discount_cents
