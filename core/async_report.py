"""Асинхронды агрегация және end-to-end есеп құбыры (Лаба №8).

sales_by_day — күн сайынғы сатылымды asyncio.gather арқылы параллель
(concurrent) есептейді: әр күн өз coroutine-інде жеке өңделеді, барлығы
бір мезетте event loop-та жоспарланады.

run_full_report — толық сценарий: жүктеу (load_seed) -> сүзу (paid) ->
ленивые агрегаттар (lazy_top_customers) -> кэш (top_products) -> дайын есеп.
"""

import asyncio
from typing import Dict, List, Tuple

from core.lazy import lazy_top_customers
from core.memo import top_products
from core.transforms import count_paid_orders, load_seed, total_sales


async def _sales_for_day(orders: Tuple, day: str) -> int:
    await asyncio.sleep(0)  # нақты async нүкте — event loop басқа coroutine-ге кезек бере алады
    return sum(order.total for order in orders if order.ts == day and order.status == "paid")


async def sales_by_day(orders: List, days: List[str]) -> Dict[str, int]:
    orders_tuple = tuple(orders)
    results = await asyncio.gather(*(_sales_for_day(orders_tuple, day) for day in days))
    return dict(zip(days, results))


async def run_full_report(seed_path: str, days: List[str], top_k: int = 5) -> dict:
    categories, products, users, orders = load_seed(seed_path)

    sales_task = asyncio.create_task(sales_by_day(orders, days))
    top_products_result = top_products(orders, products, top_k)
    top_customers_result = tuple(lazy_top_customers(orders, top_k))

    sales = await sales_task

    return {
        "sales_by_day": sales,
        "total_sales": total_sales(orders),
        "paid_count": count_paid_orders(orders),
        "top_products": top_products_result,
        "top_customers": top_customers_result,
    }
