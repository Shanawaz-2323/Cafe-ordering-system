from decimal import Decimal

from django.db import transaction

from menu.models import MenuItem
from tables.models import TableSession

from .models import Order, OrderItem, OrderItemOption

MAX_LINES = 30
MAX_QUANTITY = 20
MAX_LINE_NOTE = 200
MAX_ORDER_NOTE = 300


class OrderError(Exception):
    """An order can't be placed. The message is safe to show to customers."""


def _build_line(line):
    """Validate one cart line and compute its price from the database."""
    if not isinstance(line, dict):
        raise OrderError("Something in your cart is invalid. Please review it.")

    try:
        item = (
            MenuItem.objects.select_related("category")
            .prefetch_related("option_groups__options")
            .get(pk=int(line["item_id"]))
        )
        quantity = int(line["quantity"])
        option_ids = [int(x) for x in line.get("option_ids", [])]
    except (KeyError, TypeError, ValueError, MenuItem.DoesNotExist):
        raise OrderError("Something in your cart is invalid. Please review it.")

    if not (item.is_active and item.is_available and item.category.is_active):
        raise OrderError(f"Sorry, {item.name} is not available right now.")

    if not 1 <= quantity <= MAX_QUANTITY:
        raise OrderError(
            f"Quantity for {item.name} must be between 1 and {MAX_QUANTITY}."
        )

    if len(option_ids) != len(set(option_ids)):
        raise OrderError(f"Duplicate options chosen for {item.name}.")

    line_note = str(line.get("note", "")).strip()
    if len(line_note) > MAX_LINE_NOTE:
        raise OrderError(f"The note for {item.name} is too long.")

    selected = set(option_ids)
    chosen = []
    for group in item.option_groups.all():
        active = [o for o in group.options.all() if o.is_active]
        picked = [o for o in active if o.id in selected]
        if group.is_required and not picked:
            raise OrderError(f"Please choose an option for {group.name} ({item.name}).")
        if len(picked) > group.max_choices:
            raise OrderError(f"Too many choices for {group.name} ({item.name}).")
        chosen.extend(picked)

    # Any selected id that didn't match an active option of THIS item is invalid.
    if len(chosen) != len(selected):
        raise OrderError(f"An option for {item.name} is no longer available.")

    unit_price = item.base_price + sum((o.price_delta for o in chosen), Decimal("0"))
    return item, quantity, line_note, chosen, unit_price


@transaction.atomic
def place_order(session, cart_lines, note=""):
    """Validate a cart and create an Order. Raises OrderError on any problem."""
    session = TableSession.objects.select_for_update().get(pk=session.pk)
    if session.status == TableSession.Status.CLOSED:
        raise OrderError("This table's session has ended. Please scan the QR code again.")

    if not cart_lines:
        raise OrderError("Your cart is empty.")
    if len(cart_lines) > MAX_LINES:
        raise OrderError("Your cart has too many items.")

    note = (note or "").strip()
    if len(note) > MAX_ORDER_NOTE:
        raise OrderError("Your order note is too long.")

    built = [_build_line(line) for line in cart_lines]
    total = sum((price * qty for _, qty, _, _, price in built), Decimal("0"))

    order = Order.objects.create(session=session, note=note, total=total)
    for item, qty, line_note, chosen, price in built:
        order_item = OrderItem.objects.create(
            order=order,
            menu_item=item,
            name=item.name,
            unit_price=price,
            quantity=qty,
            note=line_note,
        )
        OrderItemOption.objects.bulk_create(
            [
                OrderItemOption(
                    order_item=order_item,
                    option=o,
                    name=o.name,
                    price_delta=o.price_delta,
                )
                for o in chosen
            ]
        )
    return order

# Public name for use by the cart screens.
build_line = _build_line


@transaction.atomic
def cancel_order_by_customer(order):
    """Customers may cancel only while the order is still 'Received'."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.RECEIVED:
        return False
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "updated_at"])
    return True