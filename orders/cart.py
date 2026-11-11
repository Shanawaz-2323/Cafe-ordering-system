from decimal import Decimal

from .services import OrderError, build_line

SESSION_KEY = "cart"


def get_cart(request):
    cart = request.session.get(SESSION_KEY, [])
    return cart if isinstance(cart, list) else []


def save_cart(request, cart):
    request.session[SESSION_KEY] = cart
    request.session.modified = True


def clear_cart(request):
    request.session.pop(SESSION_KEY, None)


def cart_count(request):
    total = 0
    for line in get_cart(request):
        try:
            total += int(line["quantity"])
        except (KeyError, TypeError, ValueError):
            continue
    return total


def describe_cart(request):
    """Return (lines, total, problems) for display.

    Lines that are no longer valid (item sold out, option removed) are dropped
    from the cart, and a message about each is returned in `problems`.
    """
    cart = get_cart(request)
    lines, valid, problems = [], [], []
    total = Decimal("0")
    for line in cart:
        try:
            item, qty, note, chosen, unit_price = build_line(line)
        except OrderError as exc:
            problems.append(str(exc))
            continue
        valid.append(line)
        line_total = unit_price * qty
        total += line_total
        lines.append(
            {
                "index": len(valid) - 1,
                "name": item.name,
                "options": [o.name for o in chosen],
                "quantity": qty,
                "note": note,
                "unit_price": unit_price,
                "line_total": line_total,
            }
        )
    if len(valid) != len(cart):
        save_cart(request, valid)
    return lines, total, problems