"""Фасады CatalogService / OrderService / AnalyticsService (Лаба №7).

Әр әдіс — core/*.py-дегі таза функциялардың композициясы (compose/pipe
арқылы). Тәуелділіктер (categories, products, users, orders) конструктор
арқылы сырттан беріледі (dependency injection) — сервис өзі ештеңе жүктемейді.
"""

from typing import Optional, Tuple

from core.compose import pipe
from core.domain import Cart, Category, Order, Product, User
from core.lazy import iter_orders_by_day, lazy_top_customers
from core.memo import segment_customers, top_products
from core.recursion import by_category, by_price_range, by_tag, flatten_categories
from core.transforms import (
    average_order_value,
    cart_line_items,
    count_paid_orders,
    total_sales,
)


class CatalogService:
    def __init__(self, categories: Tuple[Category, ...], products: Tuple[Product, ...]):
        self._categories = categories
        self._products = products

    def filter_products(
        self,
        cat_id: Optional[str] = None,
        price_range: Optional[Tuple[int, int]] = None,
        tag: Optional[str] = None,
    ) -> Tuple[Product, ...]:
        stages = []
        if cat_id is not None:
            predicate = by_category(cat_id)
            stages.append(lambda prods, pred=predicate: tuple(filter(pred, prods)))
        if price_range is not None:
            predicate = by_price_range(*price_range)
            stages.append(lambda prods, pred=predicate: tuple(filter(pred, prods)))
        if tag is not None:
            predicate = by_tag(tag)
            stages.append(lambda prods, pred=predicate: tuple(filter(pred, prods)))

        pipeline = pipe(*stages) if stages else (lambda prods: prods)
        return pipeline(self._products)

    def category_subtree_products(self, root_id: str) -> Tuple[Product, ...]:
        def subtree_ids(root: str) -> Tuple[str, ...]:
            return tuple(c.id for c in flatten_categories(self._categories, root))

        def products_in_ids(ids: Tuple[str, ...]) -> Tuple[Product, ...]:
            id_set = set(ids)
            return tuple(p for p in self._products if p.category_id in id_set)

        pipeline = pipe(subtree_ids, products_in_ids)
        return pipeline(root_id)


class OrderService:
    def __init__(self, products: Tuple[Product, ...]):
        self._products = products

    def cart_total(self, cart: Cart) -> int:
        pipeline = pipe(
            lambda c: cart_line_items(c, self._products),
            lambda lines: sum(line_total for _, _, line_total in lines),
        )
        return pipeline(cart)

    def place_order(self, cart: Cart, order_id: str, ts: str) -> Order:
        def to_lines(c: Cart):
            return cart_line_items(c, self._products)

        def to_total(lines) -> int:
            return sum(line_total for _, _, line_total in lines)

        def to_order(total: int) -> Order:
            return Order(
                id=order_id, user_id=cart.user_id, items=cart.items, total=total, ts=ts, status="paid"
            )

        pipeline = pipe(to_lines, to_total, to_order)
        return pipeline(cart)


class AnalyticsService:
    def __init__(self, products: Tuple[Product, ...], users: Tuple[User, ...], orders: Tuple[Order, ...]):
        self._products = products
        self._users = users
        self._orders = orders

    def daily_report(self, day: str, top_k: int = 5) -> dict:
        def filter_day(orders: Tuple[Order, ...]) -> Tuple[Order, ...]:
            return tuple(iter_orders_by_day(orders, day))

        def build_report(day_orders: Tuple[Order, ...]) -> dict:
            return {
                "day": day,
                "orders_count": len(day_orders),
                "paid_count": count_paid_orders(day_orders),
                "total_sales": total_sales(day_orders),
                "average_order_value": average_order_value(day_orders),
                "top_products": top_products(day_orders, self._products, top_k),
                "day_orders": day_orders,
            }

        pipeline = pipe(filter_day, build_report)
        return pipeline(self._orders)

    def top_customers_for_day(self, day: str, k: int = 5) -> Tuple[Tuple[str, int], ...]:
        pipeline = pipe(
            lambda orders: tuple(iter_orders_by_day(orders, day)),
            lambda day_orders: tuple(lazy_top_customers(day_orders, k)),
        )
        return pipeline(self._orders)

    def customer_segments(self) -> Tuple[Tuple[str, str], ...]:
        return segment_customers(self._orders, self._users)
