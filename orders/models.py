from django.db import models

from menu.models import MenuItem, Option
from tables.models import TableSession


class Order(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        PREPARING = "preparing", "Preparing"
        READY = "ready", "Ready"
        SERVED = "served", "Served"
        CANCELLED = "cancelled", "Cancelled"

    session = models.ForeignKey(
        TableSession, on_delete=models.PROTECT, related_name="orders"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.RECEIVED
    )
    note = models.CharField(max_length=300, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order #{self.pk} - {self.session.table}"


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="items"
    )
    # PROTECT: an item that has been ordered can be hidden but not deleted.
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT)
    # Snapshots, so later menu edits never change past orders.
    name = models.CharField(max_length=150)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveSmallIntegerField()
    note = models.CharField(max_length=200, blank=True)

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f"{self.quantity} x {self.name}"


class OrderItemOption(models.Model):
    order_item = models.ForeignKey(
        OrderItem, on_delete=models.CASCADE, related_name="options"
    )
    # SET_NULL: the owner may delete an option later; the snapshot remains.
    option = models.ForeignKey(Option, null=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=100)
    price_delta = models.DecimalField(max_digits=7, decimal_places=2)

    def __str__(self):
        return self.name