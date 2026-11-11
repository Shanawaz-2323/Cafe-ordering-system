import secrets

from django.db import models
from django.db.models import Q
from django.utils import timezone


def generate_token():
    return secrets.token_urlsafe(16)


class Table(models.Model):
    label = models.CharField(max_length=50, unique=True)
    token = models.CharField(
        max_length=64, unique=True, default=generate_token, editable=False
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["label"]

    def __str__(self):
        return self.label

    def regenerate_token(self):
        self.token = generate_token()
        self.save(update_fields=["token"])


class TableSession(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        BILL_REQUESTED = "bill_requested", "Bill requested"
        CLOSED = "closed", "Closed"

    table = models.ForeignKey(
        Table, on_delete=models.PROTECT, related_name="sessions"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN
    )
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-opened_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["table"],
                condition=~Q(status="closed"),
                name="one_active_session_per_table",
            )
        ]

    def __str__(self):
        return f"{self.table} ({self.get_status_display()})"

    def close(self):
        self.status = self.Status.CLOSED
        self.closed_at = timezone.now()
        self.save(update_fields=["status", "closed_at"])