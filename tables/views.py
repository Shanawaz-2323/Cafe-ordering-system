import segno
from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Prefetch
from django.shortcuts import redirect, render
from django.urls import reverse

from menu.models import Category, MenuItem

from .models import Table
from .services import get_or_open_session


def table_landing(request, token):
    table = Table.objects.filter(token=token, is_active=True).first()
    if table is None:
        return render(request, "tables/invalid.html", status=404)

    session = get_or_open_session(table)
    request.session["table_session_id"] = session.id
    return redirect("orders:menu")


@staff_member_required
def qr_sheet(request):
    base = settings.SITE_URL.rstrip("/")
    cards = []
    for table in Table.objects.filter(is_active=True):
        url = base + reverse("tables:landing", args=[table.token])
        svg = segno.make(url, error="m").svg_inline(scale=5)
        cards.append({"table": table, "svg": svg, "url": url})
    return render(request, "tables/qr_sheet.html", {"cards": cards})