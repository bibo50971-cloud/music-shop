import asyncio
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from core.async_report import run_full_report
from core.domain import Cart, Discount
from core.frp import create_shop_event_bus
from core.ftypes import safe_product, validate_order
from core.lazy import iter_orders_by_day, lazy_top_customers
from core.memo import segment_customers, timed_call, top_products
from core.recursion import by_price_range, by_tag, collect_products_recursive
from core.service import AnalyticsService, CatalogService, OrderService
from core.transforms import (   #корзинага импорттау
    add_to_cart,
    average_order_value,
    cart_line_items,
    checkout,
    count_paid_orders,
    load_seed,
    remove_from_cart,
    total_sales,
)

SEED_PATH = str(Path(__file__).resolve().parent.parent / "data" / "seed.json")

st.set_page_config(page_title="Музыкальный Интернет-Магазин", layout="wide") #иакырыбы 

categories, products, users, orders = load_seed(SEED_PATH)

if "cart" not in st.session_state:
    st.session_state.cart = Cart(id="cart_1", user_id="usr_1", items=())
if "orders" not in st.session_state:
    st.session_state.orders = orders
if "event_bus" not in st.session_state:
    st.session_state.event_bus = create_shop_event_bus()
if "event_log" not in st.session_state:
    st.session_state.event_log = []

st.sidebar.title("🎵 Music Shop")
menu = st.sidebar.radio(
    "Навигация",
    ["Overview", "Data", "Functional Core", "Pipelines", "Async/FRP", "Reports", "Tests", "About"],
)

if menu == "Overview":
    st.title("🎸 Каталог музыкальных инструментов и аксессуаров")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Всего товаров", len(products))
    col2.metric("Категорий", len(categories))
    col3.metric("Пользователей", len(users))
    col4.metric("Общие продажи", f"{total_sales(st.session_state.orders):,} ₸")

    col5, col6 = st.columns(2)
    col5.metric("Оплаченных заказов", count_paid_orders(st.session_state.orders))
    col6.metric("Средний чек", f"{average_order_value(st.session_state.orders):,.0f} ₸")

    st.divider()
    st.subheader("Витрина товаров")

    cat_names = {c.id: c.name for c in categories}
    cat_filter = st.selectbox("Фильтр по категории", ["Все"] + [c.name for c in categories]) 
    visible_products = (
        products
        if cat_filter == "Все"
        else tuple(p for p in products if cat_names.get(p.category_id) == cat_filter)
    )

    cols = st.columns(3)
    for idx, prod in enumerate(visible_products):
        with cols[idx % 3]:
            st.markdown(f"**{prod.title}**")
            st.caption(cat_names.get(prod.category_id, prod.category_id))
            st.write(f"Цена: {prod.price:,} ₸")
            if st.button("В корзину 🛒", key=f"add_{prod.id}"):
                st.session_state.cart = add_to_cart(st.session_state.cart, prod.id, 1)
                st.success(f"Добавлено: {prod.title}")

    st.divider()
    st.subheader("🛒 Ваша корзина")
    line_items = cart_line_items(st.session_state.cart, products)
    if not line_items:
        st.info("Корзина пуста")
    else:
        cart_total = 0
        for product, qty, subtotal in line_items:
            cart_total += subtotal
            c1, c2, c3 = st.columns([3, 1, 1])
            c1.write(f"**{product.title}** (x{qty})")
            c2.write(f"{subtotal:,} ₸")
            if c3.button("Удалить", key=f"del_{product.id}"):
                st.session_state.cart = remove_from_cart(st.session_state.cart, product.id)
                st.rerun()
        st.markdown(f"### Итого к оплате: {cart_total:,} ₸")
        if st.button("Оформить заказ ✅"):
            new_order = checkout(
                st.session_state.cart,
                products,
                order_id=f"ord_ui_{len(st.session_state.orders) + 1}",
                ts="2026-09-18",
            )
            st.session_state.orders = st.session_state.orders + (new_order,)
            st.session_state.cart = Cart(
                id=st.session_state.cart.id, user_id=st.session_state.cart.user_id, items=()
            )
            st.success(f"Заказ {new_order.id} оформлен на сумму {new_order.total:,} ₸")
            st.rerun()

elif menu == "Data":
    st.title("📂 Исходные данные (Data)")
    st.write(
        f"Товаров: {len(products)} · Категорий: {len(categories)} · "
        f"Пользователей: {len(users)} · Заказов: {len(st.session_state.orders)}"
    )
    tab1, tab2, tab3, tab4 = st.tabs(["Categories", "Products", "Users", "Orders"])
    with tab1:
        st.json([c.__dict__ for c in categories])
    with tab2:
        st.json([p.__dict__ for p in products])
    with tab3:
        st.json([u.__dict__ for u in users])
    with tab4:
        st.json([o.__dict__ for o in st.session_state.orders])

elif menu == "Functional Core":
    st.title("🧩 Functional Core")
    st.markdown(
        "Демонстрация чистых функций и HOF из `core/transforms.py`: "
        "`add_to_cart`, `remove_from_cart`, `checkout`, `total_sales` "
        "(построены на `map`/`filter`/`reduce`, не мутируют входные данные)."
    )
    st.code(
        "def total_sales(orders):\n"
        "    paid_orders = filter(lambda o: o.status == 'paid', orders)\n"
        "    return reduce(lambda acc, o: acc + o.total, paid_orders, 0)",
        language="python",
    )
    st.write("Проверка иммутабельности: `add_to_cart` возвращает новый объект `Cart`, исходный не меняется.")
    demo_cart = Cart(id="demo", user_id="usr_1", items=())
    demo_cart2 = add_to_cart(demo_cart, products[0].id, 2)
    col1, col2 = st.columns(2)
    col1.write("До:")
    col1.json(demo_cart.__dict__)
    col2.write("После:")
    col2.json({"id": demo_cart2.id, "user_id": demo_cart2.user_id, "items": list(demo_cart2.items)})

    st.divider()
    st.subheader("Maybe/Either — безопасные пайплайны (core/ftypes.py)")

    st.markdown("**Maybe** — поиск товара без риска `None`/исключения:")
    pid_choice = st.selectbox(
        "ID товара для поиска", [p.id for p in products[:5]] + ["unknown_id"]
    )
    price_text = (
        safe_product(products, pid_choice)
        .map(lambda p: f"{p.title}: {p.price:,} ₸")
        .get_or_else("Товар не найден")
    )
    st.write(f"`safe_product(...).map(...).get_or_else(...)` → **{price_text}**")

    st.markdown("**Either** — проверка корзины на складские остатки и скидку:")
    demo_stock = {p.id: 3 for p in products}  # искусственно малый остаток для демонстрации
    demo_discounts = (Discount("d1", "SALE10", 10, {"min_total": 10000}),)

    line_items = cart_line_items(st.session_state.cart, products)
    if not line_items:
        st.info("Добавьте товары в корзину на вкладке Overview, чтобы проверить Either-пайплайн.")
    else:
        draft_order = checkout(st.session_state.cart, products, order_id="draft", ts="2026-01-01")
        result = validate_order(draft_order, demo_stock, demo_discounts)
        if result.is_right():
            final_total = result.map(lambda o: o.total).get_or_else(draft_order.total)
            st.success(f"Either.Right: заказ валиден, итог с учётом скидки — {final_total:,} ₸")
        else:
            error = result.left_or_else({"error": "unknown"})
            st.error(f"Either.Left: {error}")

    st.divider()
    st.subheader("OrderService — фасад (core/service.py, Лаба №7)")
    st.markdown(
        "`OrderService.cart_total` и `place_order` — композиции `cart_line_items` "
        "(`core/transforms.py`) через `pipe`, собранные в сервис с внедрённой "
        "зависимостью `products` (dependency injection)."
    )

    order_service = OrderService(products)
    current_total = order_service.cart_total(st.session_state.cart)
    st.metric("OrderService.cart_total (текущая корзина)", f"{current_total:,} ₸")

    if st.button("Оформить заказ через OrderService.place_order"):
        if not st.session_state.cart.items:
            st.warning("Корзина пуста — добавьте товары на вкладке Overview.")
        else:
            new_order = order_service.place_order(
                st.session_state.cart,
                order_id=f"ord_facade_{len(st.session_state.orders) + 1}",
                ts=date.today().isoformat(),
            )
            st.session_state.orders = st.session_state.orders + (new_order,)
            st.session_state.cart = Cart(
                id=st.session_state.cart.id, user_id=st.session_state.cart.user_id, items=()
            )
            st.success(f"Заказ {new_order.id} создан через фасад, сумма {new_order.total:,} ₸")

elif menu == "Pipelines":
    st.title("🔍 Pipelines — фильтрация каталога")
    st.markdown(
        "Фильтрация каталога через замыкания `by_price_range`/`by_tag` и рекурсивный обход "
        "дерева категорий `collect_products_recursive` (из `core/recursion.py`)."
    )

    cat_names = {c.id: c.name for c in categories}
    root_choice = st.selectbox(
        "Категория (рекурсивно, с подкатегориями)", ["Все"] + [c.name for c in categories]
    )

    prices = [p.price for p in products]
    price_lo, price_hi = min(prices), max(prices)
    selected_lo, selected_hi = st.slider(
        "Диапазон цены, ₸", min_value=price_lo, max_value=price_hi, value=(price_lo, price_hi)
    )

    all_tags = sorted({tag for p in products for tag in p.tags})
    tag_choice = st.selectbox("Тег", ["Все"] + all_tags)

    if root_choice == "Все":
        base_products = products
    else:
        root_id = next(c.id for c in categories if c.name == root_choice)
        base_products = collect_products_recursive(categories, products, root_id)

    filtered = tuple(filter(by_price_range(selected_lo, selected_hi), base_products))
    if tag_choice != "Все":
        filtered = tuple(filter(by_tag(tag_choice), filtered))

    st.write(f"Найдено товаров: **{len(filtered)}**")
    for prod in filtered:
        st.write(
            f"**{prod.title}** — {cat_names.get(prod.category_id, prod.category_id)} — "
            f"{prod.price:,} ₸ — {', '.join(prod.tags) or '—'}"
        )

    st.divider()
    st.subheader("CatalogService — фасад (core/service.py, Лаба №7)")
    st.markdown(
        "Тот же фильтр по цене/тегу, но через `CatalogService.filter_products` — "
        "внутри он строит `pipe` только из тех шагов-фильтров, которые реально заданы."
    )
    catalog_service = CatalogService(categories, products)
    facade_filtered = catalog_service.filter_products(
        price_range=(selected_lo, selected_hi),
        tag=None if tag_choice == "Все" else tag_choice,
    )
    st.write(f"`CatalogService.filter_products` нашёл: **{len(facade_filtered)}** товаров")

    st.markdown("`category_subtree_products` — категория и все её подкатегории одним вызовом:")
    subtree_choice = st.selectbox("Категория для поддерева", [c.name for c in categories], key="subtree_cat")
    subtree_root_id = next(c.id for c in categories if c.name == subtree_choice)
    subtree_products = catalog_service.category_subtree_products(subtree_root_id)
    st.write(f"Товаров в поддереве «{subtree_choice}»: **{len(subtree_products)}**")

    st.markdown(
        "Все три фильтра сразу — `filter_products(cat_id, price_range, tag)` строит "
        "`pipe` из всех трёх шагов (`by_category` берёт только точное совпадение "
        "категории, без потомков):"
    )
    exact_cat_choice = st.selectbox(
        "Точная категория (без подкатегорий)", [c.name for c in categories], key="exact_cat"
    )
    exact_cat_id = next(c.id for c in categories if c.name == exact_cat_choice)
    triple_filtered = catalog_service.filter_products(
        cat_id=exact_cat_id,
        price_range=(selected_lo, selected_hi),
        tag=None if tag_choice == "Все" else tag_choice,
    )
    st.caption(
        f"Используются цена/тег из фильтра выше: {selected_lo:,}–{selected_hi:,} ₸, "
        f"тег «{tag_choice}»"
    )
    st.write(f"Категория + цена + тег вместе нашли: **{len(triple_filtered)}** товаров")

    st.divider()
    st.subheader("Ленивая потоковая обработка (core/lazy.py)")
    st.markdown(
        "`iter_orders_by_day` и `lazy_top_customers` — `yield`-генераторы: заказы "
        "обрабатываются по одному, без построения промежуточного списка. Материализация "
        "(в список для отображения) происходит только здесь, в UI, в самом конце."
    )

    available_days = sorted({o.ts for o in st.session_state.orders})
    day_choice = st.selectbox("День", available_days)
    day_orders = iter_orders_by_day(st.session_state.orders, day_choice)  # генератор, ещё не вычислен
    st.write(f"Заказы за {day_choice}:")
    for order in day_orders:  # вычисление по одному элементу за раз
        st.write(f"- {order.id} · {order.user_id} · {order.total:,} ₸ · {order.status}")

    k_customers = st.slider("Топ-K покупателей", min_value=1, max_value=10, value=5)
    user_names = {u.id: u.name for u in users}
    top_customers = lazy_top_customers(st.session_state.orders, k_customers)  # генератор
    st.write("Топ покупателей по оплаченной сумме:")
    for user_id, spend in top_customers:
        st.write(f"- {user_names.get(user_id, user_id)} — {spend:,} ₸")

elif menu == "Reports":
    st.title("📊 Reports — Top Products (cached)")
    st.markdown(
        "«Дорогая» функция `top_products` (`core/memo.py`) считает бестселлеры по всем "
        "оплаченным заказам и кэшируется через `@lru_cache`. Первый вызов — полный расчёт, "
        "повторный с теми же аргументами — мгновенно из кэша."
    )

    k = st.slider("Топ-N товаров", min_value=3, max_value=20, value=10)

    top_products.cache_clear()
    bestsellers, first_ms = timed_call(top_products, st.session_state.orders, products, k)
    _, cached_ms = timed_call(top_products, st.session_state.orders, products, k)

    col1, col2 = st.columns(2)
    col1.metric("Без кэша (1-й вызов)", f"{first_ms:.3f} мс")
    col2.metric("С кэшем (2-й вызов)", f"{cached_ms:.3f} мс")

    st.caption(f"cache_info: {top_products.cache_info()}")

    for idx, prod in enumerate(bestsellers, start=1):
        st.write(f"{idx}. **{prod.title}** — {prod.price:,} ₸")

    st.divider()
    st.subheader("Сегментация покупателей")
    st.markdown("Функция `segment_customers` (тоже с `@lru_cache`) делит пользователей по сумме оплаченных заказов.")

    segment_customers.cache_clear()
    segments = segment_customers(st.session_state.orders, users)
    user_names = {u.id: u.name for u in users}
    for user_id, segment in segments:
        st.write(f"{user_names.get(user_id, user_id)} — **{segment}**")

    st.divider()
    st.subheader("📅 Дневной отчёт (core/service.py — AnalyticsService)")
    st.markdown(
        "`AnalyticsService.daily_report` — чистых функций композиция (`compose/pipe` из "
        "`core/compose.py`): сначала заказы отфильтровываются по дню (`iter_orders_by_day`), "
        "затем из этого промежуточного результата строится отчёт. Ниже видны оба шага."
    )

    available_days = sorted({o.ts for o in st.session_state.orders})
    selected_day = st.selectbox("Выберите день", available_days)

    analytics = AnalyticsService(products, users, st.session_state.orders)
    report = analytics.daily_report(selected_day, top_k=5)

    st.caption(f"Шаг 1 — iter_orders_by_day: найдено {len(report['day_orders'])} заказ(ов) за {selected_day}")

    col1, col2, col3 = st.columns(3)
    col1.metric("Оплаченные заказы", report["paid_count"])
    col2.metric("Сумма продаж", f"{report['total_sales']:,} ₸")
    col3.metric("Средний чек", f"{report['average_order_value']:,.0f} ₸")

    st.caption("Шаг 2 — build_report: метрики + top_products (с кэшем) посчитаны из day_orders")
    if report["top_products"]:
        for idx, prod in enumerate(report["top_products"], start=1):
            st.write(f"{idx}. **{prod.title}** — {prod.price:,} ₸")
    else:
        st.info("В этот день нет оплаченных заказов.")

    top_customers = analytics.top_customers_for_day(selected_day, k=5)
    if top_customers:
        st.caption(
            "Топ покупателей за день (AnalyticsService.top_customers_for_day), "
            "сегмент — из AnalyticsService.customer_segments"
        )
        segment_by_user_id = dict(analytics.customer_segments())
        for user_id, spend in top_customers:
            segment = segment_by_user_id.get(user_id, "unknown")
            st.write(f"{user_names.get(user_id, user_id)} — {spend:,} ₸ — **{segment}**")

elif menu == "Async/FRP":
    st.title("⚡ Async/FRP — шина событий (core/frp.py)")
    st.markdown(
        "`EventBus.publish(name, payload)` рассылает событие всем подписчикам "
        "(`handle_add_to_cart`, `handle_remove`, `handle_checkout`, `handle_refund`). "
        "Каждый подписчик — чистая функция: не мутирует состояние, а возвращает новое."
    )

    demo_user = users[0].id
    demo_product = products[0].id

    col1, col2, col3, col4 = st.columns(4)
    if col1.button("ADD_TO_CART"):
        st.session_state.event_bus.publish(
            "ADD_TO_CART", {"user_id": demo_user, "product_id": demo_product, "qty": 1}
        )
        st.session_state.event_log.append(f"ADD_TO_CART · {demo_user} · {demo_product}")
    if col2.button("REMOVE"):
        st.session_state.event_bus.publish("REMOVE", {"user_id": demo_user, "product_id": demo_product})
        st.session_state.event_log.append(f"REMOVE · {demo_user} · {demo_product}")
    if col3.button("CHECKOUT"):
        st.session_state.event_bus.publish("CHECKOUT", {"user_id": demo_user, "amount": 50000})
        st.session_state.event_log.append(f"CHECKOUT · {demo_user} · 50,000 ₸")
    if col4.button("REFUND"):
        st.session_state.event_bus.publish("REFUND", {"amount": 20000})
        st.session_state.event_log.append("REFUND · 20,000 ₸")

    st.divider()
    live_state = st.session_state.event_bus.state

    col5, col6 = st.columns(2)
    col5.metric("Текущие продажи", f"{live_state['total_sales']:,} ₸")
    col6.metric("Возвраты", live_state["refunds"])

    st.subheader("Живой список корзин")
    active_carts = {uid: items for uid, items in live_state["carts"].items() if items}
    if not active_carts:
        st.info("Пока нет активности.")
    else:
        for uid, cart_items in active_carts.items():
            st.write(f"**{uid}**: {cart_items}")

    st.subheader("Журнал событий")
    for line in reversed(st.session_state.event_log[-10:]):
        st.caption(line)

    st.divider()
    st.subheader("🔁 Async: полный отчёт в один клик (core/async_report.py)")
    st.markdown(
        "`run_full_report` — end-to-end сценарий: загрузка seed.json → фильтрация "
        "оплаченных заказов → ленивые агрегаты (`lazy_top_customers`) → кэш "
        "(`top_products`) → `sales_by_day`, которая считает продажи по нескольким "
        "дням **параллельно** через `asyncio.gather` (реальный `async/await`, а не "
        "последовательный цикл)."
    )

    # run_full_report читает seed.json заново (см. ниже), поэтому список дней должен
    # совпадать с этим же источником, а не с сессионными демо-заказами
    all_days = sorted({o.ts for o in orders})
    selected_days = st.multiselect("Дни для sales_by_day", all_days, default=all_days[:3])

    if st.button("Сформировать полный отчёт"):
        full_report = asyncio.run(run_full_report(SEED_PATH, selected_days, top_k=5))

        st.caption("sales_by_day — каждый день посчитан в своей coroutine, все дни ждутся вместе")
        for day, amount in full_report["sales_by_day"].items():
            st.write(f"{day}: {amount:,} ₸")

        col7, col8 = st.columns(2)
        col7.metric("Всего продаж", f"{full_report['total_sales']:,} ₸")
        col8.metric("Оплаченных заказов", full_report["paid_count"])

        st.caption("Top products (из core/memo.py, с кэшем)")
        for idx, prod in enumerate(full_report["top_products"], start=1):
            st.write(f"{idx}. **{prod.title}** — {prod.price:,} ₸")

        st.caption("Top customers (из core/lazy.py, ленивый генератор)")
        name_by_id = {u.id: u.name for u in users}
        for user_id, spend in full_report["top_customers"]:
            st.write(f"{name_by_id.get(user_id, user_id)} — {spend:,} ₸")

else:
    st.title(f"Раздел: {menu}")
    st.info("Раздел появится в следующих лабораторных работах.")