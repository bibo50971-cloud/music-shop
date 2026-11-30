import asyncio

from core.async_report import run_full_report, sales_by_day
from core.domain import Order

ORDERS = (
    Order("o1", "u1", (), 1000, "2026-01-01", "paid"),
    Order("o2", "u2", (), 2000, "2026-01-01", "paid"),
    Order("o3", "u1", (), 500, "2026-01-02", "paid"),
    Order("o4", "u3", (), 9000, "2026-01-01", "refunded"),
)


def test_sales_by_day_sums_paid_orders_per_day():
    result = asyncio.run(sales_by_day(ORDERS, ["2026-01-01", "2026-01-02"]))
    assert result == {"2026-01-01": 3000, "2026-01-02": 500}


def test_sales_by_day_ignores_non_paid_orders():
    result = asyncio.run(sales_by_day(ORDERS, ["2026-01-01"]))
    assert result["2026-01-01"] == 3000  # o4 (refunded, 9000) не учитывается


def test_sales_by_day_returns_zero_for_day_with_no_orders():
    result = asyncio.run(sales_by_day(ORDERS, ["2026-03-01"]))
    assert result == {"2026-03-01": 0}


def test_sales_by_day_is_a_genuine_coroutine_function():
    coro = sales_by_day(ORDERS, ["2026-01-01"])
    assert asyncio.iscoroutine(coro)
    assert asyncio.run(coro) == {"2026-01-01": 3000}


def test_run_full_report_returns_all_expected_sections():
    report = asyncio.run(run_full_report("data/seed.json", ["2026-01-03"], top_k=3))
    assert set(report.keys()) == {
        "sales_by_day",
        "total_sales",
        "paid_count",
        "top_products",
        "top_customers",
    }
    assert "2026-01-03" in report["sales_by_day"]
    assert len(report["top_products"]) <= 3
    assert len(report["top_customers"]) <= 3


def test_run_full_report_totals_are_scoped_to_selected_days():
    days = ["2026-01-03", "2026-01-06", "2026-01-20"]
    report = asyncio.run(run_full_report("data/seed.json", days, top_k=5))

    assert report["total_sales"] == sum(report["sales_by_day"].values())
