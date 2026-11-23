from core.domain import Cart, Category, Order, Product, User
from core.service import AnalyticsService, CatalogService, OrderService

CATEGORIES = (
    Category("cat_root", "Instruments", None),
    Category("cat_guitars", "Guitars", "cat_root"),
)

PRODUCTS = (
    Product("p1", "Acoustic Guitar", 50000, "cat_guitars", ("wood", "acoustic")),
    Product("p2", "Electric Guitar", 90000, "cat_guitars", ("electric",)),
    Product("p3", "Synthesizer", 120000, "cat_root", ("electric",)),
)

USERS = (
    User("u1", "Aibek", "regular"),
    User("u2", "Dana", "VIP"),
)

ORDERS = (
    Order("o1", "u1", (("p1", 1),), 50000, "2026-01-01", "paid"),
    Order("o2", "u2", (("p2", 1),), 90000, "2026-01-01", "paid"),
    Order("o3", "u1", (("p3", 1),), 120000, "2026-01-02", "refunded"),
)


def test_catalog_service_filter_products_combines_predicates():
    service = CatalogService(CATEGORIES, PRODUCTS)
    result = service.filter_products(cat_id="cat_guitars", price_range=(0, 60000))
    assert result == (PRODUCTS[0],)


def test_catalog_service_category_subtree_products_includes_descendants():
    service = CatalogService(CATEGORIES, PRODUCTS)
    result = service.category_subtree_products("cat_root")
    assert set(p.id for p in result) == {"p1", "p2", "p3"}


def test_order_service_cart_total_sums_line_items():
    service = OrderService(PRODUCTS)
    cart = Cart(id="c1", user_id="u1", items=(("p1", 2), ("p2", 1)))
    assert service.cart_total(cart) == 50000 * 2 + 90000


def test_order_service_place_order_builds_paid_order_from_cart():
    service = OrderService(PRODUCTS)
    cart = Cart(id="c1", user_id="u1", items=(("p1", 1),))
    order = service.place_order(cart, order_id="new_order", ts="2026-03-01")
    assert order.total == 50000
    assert order.status == "paid"
    assert order.user_id == "u1"


def test_analytics_service_daily_report_aggregates_only_that_day():
    service = AnalyticsService(PRODUCTS, USERS, ORDERS)
    report = service.daily_report("2026-01-01")
    assert report["orders_count"] == 2
    assert report["total_sales"] == 140000
    assert report["day"] == "2026-01-01"
