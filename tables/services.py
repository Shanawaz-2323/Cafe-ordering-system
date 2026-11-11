from django.db import IntegrityError, transaction

from .models import TableSession


def get_or_open_session(table):
    """Return the table's active session, opening one if none exists."""
    active = table.sessions.exclude(status=TableSession.Status.CLOSED).first()
    if active:
        return active
    try:
        with transaction.atomic():
            return TableSession.objects.create(table=table)
    except IntegrityError:
        # Another phone opened it at the same moment; use that one.
        return table.sessions.exclude(status=TableSession.Status.CLOSED).first()