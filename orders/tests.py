from decimal import Decimal

from django.test import TestCase

from menu.models import Category, MenuItem, Option, OptionGroup
from tables.models import Table, TableSession

from .models import Order
from .services import OrderError, cancel_order_by_customer, place_order


class PlaceOrderTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Coffee")
        self.item = MenuItem.objects.create(
            category=self.category, name="Latte", base_price=Decimal("100")
        )
        size = OptionGroup.objects.create(
            item=self.item, name="Size", is_required=True, max_choices=1
        )
        self.small = Option.objects.create(group=size, name="Small", price_delta=Decimal("0"))
        self.large = Option.objects.create(group=size, name="Large", price_delta=Decimal("40"))
        extras = OptionGroup.objects.create(item=self.item, name="Extras", max_choices=2)
        self.shot = Option.objects.create(group=extras, name="Shot", price_delta=Decimal("25"))
        self.syrup = Option.objects.create(group=extras, name="Syrup", price_delta=Decimal("15"))
        self.cream = Option.objects.create(group=extras, name="Cream", price_delta=Decimal("10"))

        self.table = Table.objects.create(label="Table 1")
        self.session = TableSession.objects.create(table=self.table)

    def line(self, option_ids=None, quantity=1, **extra):
        data = {
            "item_id": self.item.id,
            "option_ids": [self.small.id] if option_ids is None else option_ids,
            "quantity": quantity,
        }
        data.update(extra)
        return data

    def test_total_is_calculated_from_database_prices(self):
        order = place_order(
            self.session, [self.line([self.large.id, self.shot.id], quantity=2)]
        )
        self.assertEqual(order.total, Decimal("330"))  # (100 + 40 + 25) * 2

    def test_client_supplied_price_is_ignored(self):
        order = place_order(self.session, [self.line(price="1", unit_price="1")])
        self.assertEqual(order.total, Decimal("100"))

    def test_missing_required_option_is_rejected(self):
        with self.assertRaises(OrderError):
            place_order(self.session, [self.line(option_ids=[])])

    def test_option_from_another_item_is_rejected(self):
        other = MenuItem.objects.create(
            category=self.category, name="Tea", base_price=Decimal("50")
        )
        group = OptionGroup.objects.create(item=other, name="Sugar")
        foreign = Option.objects.create(group=group, name="Sugar", price_delta=Decimal("0"))
        with self.assertRaises(OrderError):
            place_order(self.session, [self.line([self.small.id, foreign.id])])

    def test_too_many_choices_in_a_group_is_rejected(self):
        with self.assertRaises(OrderError):
            place_order(
                self.session,
                [self.line([self.small.id, self.shot.id, self.syrup.id, self.cream.id])],
            )

    def test_unavailable_item_is_rejected(self):
        self.item.is_available = False
        self.item.save()
        with self.assertRaises(OrderError):
            place_order(self.session, [self.line()])

    def test_inactive_option_is_rejected(self):
        self.large.is_active = False
        self.large.save()
        with self.assertRaises(OrderError):
            place_order(self.session, [self.line([self.large.id])])

    def test_closed_session_is_rejected(self):
        self.session.close()
        with self.assertRaises(OrderError):
            place_order(self.session, [self.line()])

    def test_empty_cart_is_rejected(self):
        with self.assertRaises(OrderError):
            place_order(self.session, [])

    def test_bad_quantities_are_rejected(self):
        for qty in (0, -1, 21):
            with self.assertRaises(OrderError):
                place_order(self.session, [self.line(quantity=qty)])

    def test_garbage_cart_data_is_rejected(self):
        for bad in ("hello", {"item_id": "abc", "quantity": 1}, {"quantity": 1}):
            with self.assertRaises(OrderError):
                place_order(self.session, [bad])

    def test_price_is_snapshotted_on_the_order(self):
        order = place_order(self.session, [self.line([self.large.id])])
        self.item.base_price = Decimal("999")
        self.item.save()
        order.refresh_from_db()
        order_item = order.items.get()
        self.assertEqual(order_item.unit_price, Decimal("140"))
        self.assertEqual(order.total, Decimal("140"))

    def test_customer_can_cancel_while_received(self):
        order = place_order(self.session, [self.line()])
        self.assertTrue(cancel_order_by_customer(order))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)

    def test_customer_cannot_cancel_after_preparing(self):
        order = place_order(self.session, [self.line()])
        order.status = Order.Status.PREPARING
        order.save()
        self.assertFalse(cancel_order_by_customer(order))