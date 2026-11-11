from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("menu/", views.menu, name="menu"),
    path("menu/item/<int:item_id>/", views.item_detail, name="item_detail"),
    path("cart/", views.cart_view, name="cart"),
    path("cart/update/<int:index>/", views.cart_update, name="cart_update"),
    path("cart/place/", views.place, name="place"),
    path("orders/", views.order_list, name="order_list"),
    path("order/<int:order_id>/", views.order_status, name="order_status"),
    path("order/<int:order_id>/cancel/", views.order_cancel, name="order_cancel"),
]