from functools import wraps

from django.contrib import messages
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from menu.models import Category, MenuItem
from tables.models import TableSession

from .cart import (
    cart_count,
    clear_cart,
    describe_cart,
    get_cart,
    save_cart,
)
from .models import Order
from .services import (
    MAX_QUANTITY,
    OrderError,
    build_line,
    cancel_order_by_customer,
    place_order,
)


def current_session(request):
    session_id = request.session.get("table_session_id")
    if not session_id:
        return None
    return (
        TableSession.objects.select_related("table")
        .exclude(status=TableSession.Status.CLOSED)
        .filter(pk=session_id)
        .first()
    )


def require_session(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        session = current_session(request)
        if session is None:
            return render(request, "orders/scan_again.html", status=403)
        request.table_session = session
        return view(request, *args, **kwargs)

    return wrapper


def ctx(request, **extra):
    data = {
        "table": request.table_session.table,
        "cart_count": cart_count(request),
    }
    data.update(extra)
    return data


@require_session
def menu(request):
    categories = Category.objects.filter(is_active=True).prefetch_related(
        Prefetch("items", queryset=MenuItem.objects.filter(is_active=True))
    )
    return render(request, "orders/menu.html", ctx(request, categories=categories))


@require_session
def item_detail(request, item_id):
    item = get_object_or_404(
        MenuItem.objects.select_related("category").prefetch_related(
            "option_groups__options"
        ),
        pk=item_id,
        is_active=True,
        category__is_active=True,
    )
    groups = [
        {"group": g, "options": [o for o in g.options.all() if o.is_active]}
        for g in item.option_groups.all()
    ]

    if request.method == "POST":
        option_ids = []
        for g in item.option_groups.all():
            for value in request.POST.getlist(f"group_{g.id}"):
                if value.isdigit():
                    option_ids.append(int(value))
        line = {
            "item_id": item.id,
            "option_ids": option_ids,
            "quantity": request.POST.get("quantity", "1"),
            "note": request.POST.get("note", ""),
        }
        try:
            build_line(line)  # validates everything; raises OrderError if bad
        except OrderError as exc:
            messages.error(request, str(exc))
        else:
            line["quantity"] = int(line["quantity"])
            cart = get_cart(request)
            cart.append(line)
            save_cart(request, cart)
            messages.success(request, f"Added {item.name} to your cart.")
            return redirect("orders:menu")

    return render(
        request,
        "orders/item_detail.html",
        ctx(request, item=item, groups=groups, max_quantity=MAX_QUANTITY),
    )


@require_session
def cart_view(request):
    lines, total, problems = describe_cart(request)
    for problem in problems:
        messages.warning(request, problem)
    return render(
        request,
        "orders/cart.html",
        ctx(request, lines=lines, total=total, max_quantity=MAX_QUANTITY),
    )


@require_session
@require_POST
def cart_update(request, index):
    cart = get_cart(request)
    if 0 <= index < len(cart):
        if request.POST.get("action") == "remove":
            cart.pop(index)
        else:
            try:
                qty = int(request.POST.get("quantity", ""))
            except ValueError:
                qty = 0
            if 1 <= qty <= MAX_QUANTITY:
                cart[index]["quantity"] = qty
            else:
                messages.error(
                    request, f"Quantity must be between 1 and {MAX_QUANTITY}."
                )
        save_cart(request, cart)
    return redirect("orders:cart")


@require_session
@require_POST
def place(request):
    cart = get_cart(request)
    if not cart:
        messages.error(request, "Your cart is empty.")
        return redirect("orders:menu")
    try:
        order = place_order(request.table_session, cart, request.POST.get("note", ""))
    except OrderError as exc:
        messages.error(request, str(exc))
        return redirect("orders:cart")
    clear_cart(request)
    return redirect("orders:order_status", order_id=order.id)


@require_session
def order_status(request, order_id):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__options"),
        pk=order_id,
        session=request.table_session,
    )
    return render(request, "orders/order_status.html", ctx(request, order=order))


@require_session
def order_list(request):
    orders = request.table_session.orders.prefetch_related("items")
    return render(request, "orders/order_list.html", ctx(request, orders=orders))


@require_session
@require_POST
def order_cancel(request, order_id):
    order = get_object_or_404(Order, pk=order_id, session=request.table_session)
    if cancel_order_by_customer(order):
        messages.success(request, "Your order was cancelled.")
    else:
        messages.error(
            request, "Sorry, this order is already being prepared and can't be cancelled."
        )
    return redirect("orders:order_status", order_id=order.id)