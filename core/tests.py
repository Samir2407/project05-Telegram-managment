import asyncio
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation

from core import telegram, worker
from core.forms import PostForm
from core.models import (
    Basket,
    BasketItem,
    Category,
    City,
    Language,
    Listing,
    Post,
    Product,
    Promo,
    Rubric,
    Store,
    Unit,
)
from core.services import (
    fail_missed_scheduled,
    get_active_promos,
    get_basket_comparison,
    get_latest_prices,
    get_price_chart_data,
    get_product_comparison,
    resolve_current_price,
)


class CatalogTestCase(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Grocery")
        self.city = City.objects.create(name="Farğona", hashtag="#farğona")
        self.store = Store.objects.create(name="Main Store", city=self.city)

    def make_product(self, name="Milk", **kwargs):
        fields = {
            "size": Decimal("1"),
            "unit": Unit.L,
            "category": self.category,
        }
        fields.update(kwargs)
        return Product.objects.create(name=name, **fields)

    def make_store(self, name, city=None, is_active=True):
        return Store.objects.create(name=name, city=city or self.city, is_active=is_active)

    def make_listing(self, product=None, store=None, price=None, **kwargs):
        listing = Listing.objects.create(
            product=product or self.make_product(),
            store=store or self.store,
            **kwargs,
        )
        if price is not None:
            listing.record_price(price)
        return listing


class ServicesTests(CatalogTestCase):
    def test_current_price_prefers_active_promo(self):
        listing = self.make_listing(price=Decimal("1000"))
        now = timezone.now()
        listing.record_promo(
            Decimal("800"),
            old_value=Decimal("1000"),
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=1),
        )

        price = get_latest_prices([listing.product_id])[listing.pk]
        promo = get_active_promos([listing.product_id])[listing.pk]

        self.assertEqual(resolve_current_price(price, promo), Decimal("800"))
        self.assertEqual(resolve_current_price(price, None), Decimal("1000"))
        self.assertIsNone(resolve_current_price(None, None))

    def test_expired_and_future_promos_are_not_active(self):
        listing = self.make_listing(price=Decimal("1000"))
        now = timezone.now()
        listing.record_promo(
            Decimal("900"),
            starts_at=now - timedelta(hours=2),
            ends_at=now - timedelta(hours=1),
        )
        self.assertNotIn(listing.pk, get_active_promos([listing.product_id]))

        listing.record_promo(
            Decimal("700"),
            starts_at=now + timedelta(hours=1),
            ends_at=now + timedelta(hours=2),
        )
        self.assertNotIn(listing.pk, get_active_promos([listing.product_id]))

    def test_comparison_marks_cheapest_and_keeps_unavailable_rows(self):
        product = self.make_product()
        cheap_a = self.make_store("Store A")
        cheap_b = self.make_store("Store B")
        expensive = self.make_store("Store C")
        inactive_store = self.make_store("Store D", is_active=False)

        self.make_listing(product=product, store=cheap_a, price=Decimal("100"))
        self.make_listing(product=product, store=cheap_b, price=Decimal("100"))
        self.make_listing(product=product, store=expensive, price=Decimal("200"))
        unavailable = self.make_listing(
            product=product,
            store=inactive_store,
            price=Decimal("50"),
        )

        _, rows, available_rows, cheapest, average = get_product_comparison(product)

        self.assertEqual(len(rows), 4)
        self.assertEqual(len(available_rows), 3)
        self.assertEqual(average, "133")
        self.assertEqual(
            {row["store_name"] for row in rows if row["is_best"]},
            {"Store A · Farğona", "Store B · Farğona"},
        )
        self.assertEqual(cheapest["price"], Decimal("100"))
        self.assertFalse(next(row for row in rows if row["listing"] == unavailable)["available"])

    def test_comparison_uses_active_promo_price(self):
        listing = self.make_listing(price=Decimal("2000"))
        now = timezone.now()
        listing.record_promo(
            Decimal("1500"),
            old_value=Decimal("2000"),
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=1),
        )

        _, rows, *_ = get_product_comparison(listing.product)
        row = rows[0]

        self.assertEqual(row["price"], Decimal("1500"))
        self.assertEqual(row["promo_percent"], 25)
        self.assertEqual(row["previous_price_display"], "2,000")

    def test_chart_carries_prices_forward_and_keeps_gaps(self):
        listing = self.make_listing()
        today = timezone.localdate()
        listing.record_price(Decimal("100"), starts_at=today - timedelta(days=3))
        listing.record_price(Decimal("130"), starts_at=today - timedelta(days=1))

        chart = get_price_chart_data(listing, today, 5)

        self.assertEqual(chart["values"], [None, 100.0, 100.0, 130.0, 130.0])
        self.assertEqual(len(chart["labels"]), 5)

    def test_chart_without_prices_is_empty(self):
        listing = self.make_listing()

        chart = get_price_chart_data(listing, timezone.localdate(), 5)

        self.assertEqual(chart, {"labels": [], "values": []})

    def test_basket_total_requires_every_item(self):
        product_1 = self.make_product("Milk")
        product_2 = self.make_product("Bread", unit=Unit.PCS)
        store_a = self.make_store("Store A")
        store_b = self.make_store("Store B")
        store_c = self.make_store("Store C")

        self.make_listing(product=product_1, store=store_a, price=Decimal("10"))
        self.make_listing(product=product_2, store=store_a, price=Decimal("20"))
        self.make_listing(product=product_1, store=store_b, price=Decimal("9"))
        self.make_listing(product=product_2, store=store_b, price=Decimal("19"))
        self.make_listing(product=product_1, store=store_c, price=Decimal("5"))

        basket = Basket.objects.create(name="Weekly basket")
        BasketItem.objects.create(basket=basket, product=product_1, quantity=2)
        BasketItem.objects.create(basket=basket, product=product_2, quantity=1)

        _, rows, available_rows, cheapest, average = get_basket_comparison(basket)
        totals = {row["store"].name: row["total"] for row in rows}

        self.assertEqual(
            totals,
            {"Store A": Decimal("40"), "Store B": Decimal("37"), "Store C": None},
        )
        self.assertEqual(len(available_rows), 2)
        self.assertEqual(cheapest["store"].name, "Store B")
        self.assertEqual(average, "39")

    def test_missed_scheduled_posts_fail(self):
        now = timezone.now()
        due = Post.objects.create(
            status=Post.Status.SCHEDULED,
            scheduled_at=now - timedelta(minutes=1),
        )
        future = Post.objects.create(
            status=Post.Status.SCHEDULED,
            scheduled_at=now + timedelta(hours=1),
        )
        draft = Post.objects.create(status=Post.Status.DRAFT)

        updated = fail_missed_scheduled()

        due.refresh_from_db()
        future.refresh_from_db()
        draft.refresh_from_db()
        self.assertEqual(updated, 1)
        self.assertEqual(due.status, Post.Status.FAILED)
        self.assertEqual(due.error, "Missed the scheduled time.")
        self.assertEqual(future.status, Post.Status.SCHEDULED)
        self.assertEqual(draft.status, Post.Status.DRAFT)


class ModelTests(CatalogTestCase):
    def test_record_price_increments_sequence_and_pointer(self):
        listing = self.make_listing()
        started = timezone.localdate()

        listing.record_price(Decimal("100"), starts_at=started - timedelta(days=1))
        listing.record_price(Decimal("200"), starts_at=started)
        listing.refresh_from_db()

        self.assertEqual(listing.latest_price_seq, 2)
        self.assertEqual(
            list(listing.prices.order_by("seq").values_list("seq", "value_uzs")),
            [(1, Decimal("100")), (2, Decimal("200"))],
        )
        self.assertEqual(listing.prices.get(seq=2).starts_at, started)

    def test_record_promo_increments_sequence_and_pointer(self):
        listing = self.make_listing()
        now = timezone.now()

        listing.record_promo(
            Decimal("80"),
            old_value=Decimal("100"),
            starts_at=now,
            ends_at=now + timedelta(days=1),
        )
        listing.record_promo(Decimal("70"), starts_at=now)
        listing.refresh_from_db()

        self.assertEqual(listing.latest_promo_seq, 2)
        self.assertEqual(
            list(listing.promos.order_by("seq").values_list("seq", "value_uzs")),
            [(1, Decimal("80")), (2, Decimal("70"))],
        )

    def test_city_hashtag_must_start_with_hash(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            City.objects.create(name="Qöqon", hashtag="qöqon")

    def test_listing_is_unique_per_product_and_store(self):
        listing = self.make_listing()

        with self.assertRaises(IntegrityError), transaction.atomic():
            Listing.objects.create(product=listing.product, store=listing.store)

    def test_promo_must_end_after_it_starts(self):
        listing = self.make_listing()
        now = timezone.now()

        with self.assertRaises(IntegrityError), transaction.atomic():
            Promo.objects.create(
                listing=listing,
                seq=1,
                value_uzs=Decimal("1"),
                starts_at=now,
                ends_at=now,
            )

    def test_basket_item_quantity_must_be_positive(self):
        basket = Basket.objects.create(name="Basket")
        product = self.make_product()

        with self.assertRaises(IntegrityError), transaction.atomic():
            BasketItem.objects.create(basket=basket, product=product, quantity=0)


class TelegramTests(CatalogTestCase):
    def test_check_length_uses_utf16_units(self):
        self.assertIsNone(telegram.check_length("a" * 4096, "", False))
        self.assertEqual(telegram.check_length("a" * 4097, "", False), "4097 / 4096")
        self.assertIsNone(telegram.check_length("😀" * 512, "", True))
        self.assertEqual(telegram.check_length("😀" * 513, "", True), "1026 / 1024")

    def test_hashtags_combine_rubric_city_and_extra_tags(self):
        post = Post.objects.create(
            rubric=Rubric.PRICE.value,
            text="Prices",
            extra_hashtags="#deal #Farğona",
        )
        post.cities.add(self.city)

        self.assertEqual(telegram.hashtags(post), "#narxlar #farğona #deal")

    def test_render_escapes_text_and_appends_hashtags(self):
        post = Post.objects.create(
            rubric=Rubric.TIP.value,
            text="<b>Tip</b>",
            extra_hashtags="#deal",
        )

        self.assertEqual(telegram.render(post), "&lt;b&gt;Tip&lt;/b&gt;\n\n#maslahat #deal")

    def test_check_hashtag(self):
        self.assertIsNone(telegram.check_hashtag("#qöqon"))
        with translation.override("en"):
            self.assertIn("must start", telegram.check_hashtag("qöqon"))
            self.assertIn("letter", telegram.check_hashtag("#123"))

    def test_post_form_rejects_text_over_limit_after_hashtags(self):
        form = PostForm(
            data={
                "rubric": Rubric.PRICE.value,
                "language": Language.EN.value,
                "text": "a" * 4096,
                "cities": [self.city.pk],
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("text", form.errors)


class WorkerTests(CatalogTestCase):
    async def test_publish_due_marks_due_post_published_once(self):
        post = await Post.objects.acreate(
            status=Post.Status.SCHEDULED,
            scheduled_at=timezone.now() - timedelta(minutes=1),
        )

        with patch("core.worker.telegram.send", AsyncMock(return_value=77)) as send:
            await worker.publish_due(object(), asyncio.Lock())
            await worker.publish_due(object(), asyncio.Lock())

        post = await Post.objects.aget(pk=post.pk)
        self.assertEqual(post.status, Post.Status.PUBLISHED)
        self.assertEqual(post.telegram_message_id, 77)
        self.assertEqual(post.error, "")
        self.assertIsNotNone(post.published_at)
        send.assert_awaited_once()

    async def test_publish_due_marks_post_failed_when_sending_fails(self):
        post = await Post.objects.acreate(
            status=Post.Status.SCHEDULED,
            scheduled_at=timezone.now() - timedelta(minutes=1),
        )

        with (
            patch(
                "core.worker.telegram.send",
                AsyncMock(side_effect=RuntimeError("telegram down")),
            ) as send,
            self.assertLogs("core.worker", level="ERROR"),
        ):
            await worker.publish_due(object(), asyncio.Lock())
            await worker.publish_due(object(), asyncio.Lock())

        post = await Post.objects.aget(pk=post.pk)
        self.assertEqual(post.status, Post.Status.FAILED)
        self.assertEqual(post.error, "telegram down")
        self.assertIsNone(post.telegram_message_id)
        self.assertIsNone(post.published_at)
        send.assert_awaited_once()

    async def test_publish_due_skips_future_posts(self):
        post = await Post.objects.acreate(
            status=Post.Status.SCHEDULED,
            scheduled_at=timezone.now() + timedelta(hours=1),
        )

        with patch("core.worker.telegram.send", AsyncMock()) as send:
            await worker.publish_due(object(), asyncio.Lock())

        post = await Post.objects.aget(pk=post.pk)
        self.assertEqual(post.status, Post.Status.SCHEDULED)
        send.assert_not_awaited()

    async def test_fail_interrupted_marks_publishing_failed(self):
        post = await Post.objects.acreate(status=Post.Status.PUBLISHING)

        await worker.fail_interrupted()

        post = await Post.objects.aget(pk=post.pk)
        self.assertEqual(post.status, Post.Status.FAILED)
        self.assertIn("Worker stopped while sending", post.error)

    @override_settings(TELEGRAM_CHANNEL_ID="@valley")
    async def test_channel_copy_links_post_and_removes_comments_when_disabled(self):
        post = await Post.objects.acreate(
            status=Post.Status.PUBLISHED,
            telegram_message_id=123,
            comments_enabled=False,
        )
        message = SimpleNamespace(
            forward_origin=SimpleNamespace(
                chat=SimpleNamespace(id=-100, username="valley"),
                message_id=123,
            ),
            message_id=456,
        )

        with patch("core.worker.telegram.delete_discussion_copy", AsyncMock()) as delete:
            await worker.on_channel_copy(message, object(), asyncio.Lock())

        post = await Post.objects.aget(pk=post.pk)
        self.assertEqual(post.discussion_message_id, 456)
        delete.assert_awaited_once()


@override_settings(REQUIRED_ENV_VARS=())
class ViewTests(CatalogTestCase):
    def setUp(self):
        super().setUp()
        self.user = get_user_model().objects.create_user(
            username="operator", password="secret", is_staff=True
        )
        self.client.force_login(self.user)

    def test_dashboard_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_non_staff_user_is_denied(self):
        self.client.logout()
        user = get_user_model().objects.create_user(username="viewer", password="secret")
        self.client.force_login(user)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 403)

    def test_schedule_post_sets_status_and_time(self):
        post = Post.objects.create(
            rubric=Rubric.PROMO.value,
            language=Language.EN.value,
            text="A scheduled post",
        )
        scheduled_at = (timezone.localtime() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")

        response = self.client.post(
            reverse("post_detail", args=[post.pk]),
            {
                "action": "schedule",
                "rubric": Rubric.PROMO.value,
                "language": Language.EN.value,
                "text": post.text,
                "scheduled_at": scheduled_at,
                "comments_enabled": "on",
            },
        )
        post.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(post.status, Post.Status.SCHEDULED)
        self.assertIsNotNone(post.scheduled_at)

    def test_published_post_cannot_be_edited(self):
        post = Post.objects.create(
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
            rubric=Rubric.PROMO.value,
            language=Language.EN.value,
            text="Old text",
        )

        response = self.client.post(
            reverse("post_detail", args=[post.pk]),
            {
                "action": "edit",
                "rubric": Rubric.PROMO.value,
                "language": Language.EN.value,
                "text": "New text",
            },
        )
        post.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertIn("tab=preview", response["Location"])
        self.assertEqual(post.text, "Old text")

    def test_core_pages_render(self):
        product = self.make_product()
        self.make_listing(product=product, price=Decimal("100"))
        basket = Basket.objects.create(name="Basket")
        BasketItem.objects.create(basket=basket, product=product)
        post = Post.objects.create(status=Post.Status.DRAFT, text="Draft")

        urls = [
            reverse("dashboard"),
            reverse("product_list"),
            reverse("product_detail", args=[product.pk]),
            reverse("basket_list"),
            reverse("basket_detail", args=[basket.pk]),
            reverse("post_list"),
            reverse("post_detail", args=[post.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


@override_settings(REQUIRED_ENV_VARS=())
class GeneratorViewTests(CatalogTestCase):
    def setUp(self):
        super().setUp()
        self.user = get_user_model().objects.create_user(
            username="operator", password="secret", is_staff=True
        )
        self.client.force_login(self.user)
        self.client.defaults["HTTP_ACCEPT_LANGUAGE"] = "en"

    def generate(self, kind, **data):
        payload = {"kind": kind, "language": "en", "limit": "10"}
        payload.update(data)
        return self.client.post(reverse("post_generate"), payload)

    def test_price_post_lists_cheapest_stores_in_order_and_honours_limit(self):
        product = self.make_product("Milk")
        store_a = self.make_store("Store A")
        store_b = self.make_store("Store B")
        store_c = self.make_store("Store C")
        self.make_listing(product=product, store=store_a, price=Decimal("300"))
        self.make_listing(product=product, store=store_b, price=Decimal("100"))
        self.make_listing(product=product, store=store_c, price=Decimal("200"))

        response = self.generate("price", limit="2", product=product.pk)

        post = Post.objects.get()
        self.assertRedirects(response, reverse("post_detail", args=[post.pk]))
        self.assertEqual(post.status, Post.Status.DRAFT)
        self.assertIsNone(post.scheduled_at)
        self.assertEqual(post.rubric, Rubric.PRICE.value)
        self.assertLess(post.text.index("Store B"), post.text.index("Store C"))
        self.assertNotIn("Store A", post.text)
        self.assertIn("Showing the top 2 of 3.", post.text)
        self.assertEqual(
            set(post.stores.values_list("pk", flat=True)),
            {store_b.pk, store_c.pk},
        )
        self.assertEqual(list(post.products.values_list("pk", flat=True)), [product.pk])
        self.assertEqual(list(post.cities.values_list("pk", flat=True)), [self.city.pk])

    def test_promotion_post_uses_running_promos_and_biggest_discount_first(self):
        now = timezone.now()
        milk = self.make_product("Milk")
        bread = self.make_product("Bread", unit=Unit.PCS)
        milk_store = self.make_store("Milk Store")
        bread_store = self.make_store("Bread Store")
        milk_listing = self.make_listing(product=milk, store=milk_store, price=Decimal("1000"))
        bread_listing = self.make_listing(
            product=bread, store=bread_store, price=Decimal("1000")
        )
        milk_listing.record_promo(
            Decimal("700"),
            old_value=Decimal("1000"),
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=1),
        )
        bread_listing.record_promo(
            Decimal("400"),
            old_value=Decimal("1000"),
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=1),
        )

        self.generate("promo", promotion_source=f"city:{self.city.pk}")

        post = Post.objects.get()
        self.assertEqual(post.rubric, Rubric.PROMO.value)
        self.assertIn("Current promotions: Farğona", post.text)
        self.assertLess(post.text.index("Bread"), post.text.index("Milk"))
        self.assertEqual(post.products.count(), 2)
        self.assertEqual(post.stores.count(), 2)

    def test_basket_post_filters_by_city_and_uses_post_language(self):
        other_city = City.objects.create(name="Qöqon", hashtag="#qöqon")
        milk = self.make_product("Milk")
        bread = self.make_product("Bread", unit=Unit.PCS)
        for product in (milk, bread):
            self.make_listing(product=product, store=self.store, price=Decimal("10"))
        expensive = self.make_store("Store Expensive")
        cheap = self.make_store("Store Cheap")
        for product in (milk, bread):
            self.make_listing(product=product, store=expensive, price=Decimal("30"))
            self.make_listing(product=product, store=cheap, price=Decimal("20"))
        other_store = self.make_store("Other City Store", city=other_city)
        for product in (milk, bread):
            self.make_listing(product=product, store=other_store, price=Decimal("1"))
        basket = Basket.objects.create(name="Weekly basket")
        BasketItem.objects.create(basket=basket, product=milk)
        BasketItem.objects.create(basket=basket, product=bread)

        self.generate(
            "basket",
            language="ru",
            basket=basket.pk,
            city=self.city.pk,
        )

        post = Post.objects.get()
        self.assertEqual(post.rubric, Rubric.COMPARE.value)
        self.assertEqual(post.language, Language.RU.value)
        self.assertIn("Где корзина", post.text)
        self.assertNotIn("Other City Store", post.text)
        self.assertLess(post.text.index("Store Cheap"), post.text.index("Store Expensive"))
        self.assertEqual(list(post.cities.values_list("pk", flat=True)), [self.city.pk])
        self.assertEqual(post.products.count(), 2)

    def test_new_store_post_only_from_store_marked_as_new(self):
        store = Store.objects.create(
            name="New Market",
            city=self.city,
            address="Navoiy 1",
            opening_date=timezone.localdate() + timedelta(days=5),
            is_new=True,
        )

        self.generate("new_store", language="uz", store=store.pk)

        post = Post.objects.get()
        self.assertEqual(post.status, Post.Status.DRAFT)
        self.assertEqual(post.rubric, Rubric.NEWS.value)
        self.assertEqual(post.language, Language.UZ.value)
        self.assertIn("Yangi dökon: New Market", post.text)
        self.assertIn("Manzil: Navoiy 1", post.text)
        self.assertEqual(list(post.stores.values_list("pk", flat=True)), [store.pk])
        self.assertEqual(list(post.cities.values_list("pk", flat=True)), [self.city.pk])

    def test_new_store_post_rejects_store_not_marked_as_new(self):
        old_store = self.make_store("Old Store")

        response = self.generate("new_store", store=old_store.pk)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Post.objects.exists())

    def test_generator_without_data_creates_no_draft(self):
        product = self.make_product("Milk")

        with translation.override("en"):
            response = self.generate("price", product=product.pk)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Post.objects.exists())
        self.assertContains(response, "no current prices at active stores")

    def test_price_post_uses_russian_product_name(self):
        product = self.make_product("Milk", name_ru="Молоко")
        self.make_listing(product=product, price=Decimal("100"))

        self.generate("price", language="ru", product=product.pk)

        post = Post.objects.get()
        self.assertIn("Цены на Молоко:", post.text)
        self.assertNotIn("Milk", post.text)

    def test_contextual_promotion_and_new_store_buttons_exist(self):
        new_store = Store.objects.create(name="New Store", city=self.city, is_new=True)
        old_store = self.make_store("Old Store")

        settings_page = self.client.get(reverse("settings"))
        self.assertContains(
            settings_page,
            f"{reverse('post_generate')}?type=promo&amp;city={self.city.pk}",
        )
        new_store_page = self.client.get(reverse("store_edit", args=[new_store.pk]))
        self.assertContains(
            new_store_page,
            f"{reverse('post_generate')}?type=promo&amp;store={new_store.pk}",
        )
        self.assertContains(
            new_store_page,
            f"{reverse('post_generate')}?type=new_store&amp;store={new_store.pk}",
        )
        self.assertContains(new_store_page, "Generate opening post")
        old_store_page = self.client.get(reverse("store_edit", args=[old_store.pk]))
        self.assertContains(old_store_page, "Generate promotions post")
        self.assertNotContains(old_store_page, "Generate opening post")

    def test_generator_pages_and_contextual_buttons_exist(self):
        product = self.make_product("Milk")
        listing = self.make_listing(product=product, price=Decimal("100"))
        basket = Basket.objects.create(name="Basket")
        BasketItem.objects.create(basket=basket, product=product)

        for query in (
            "type=promo",
            f"type=price&product={product.pk}",
            f"type=basket&basket={basket.pk}",
            "type=new_store",
        ):
            with self.subTest(query=query):
                self.assertEqual(
                    self.client.get(reverse("post_generate") + "?" + query).status_code,
                    200,
                )

        price_page = self.client.get(
            reverse("post_generate") + f"?type=price&product={product.pk}"
        )
        self.assertContains(price_page, f'name="product" value="{product.pk}"')
        promo_page = self.client.get(
            reverse("post_generate") + f"?type=promo&city={self.city.pk}"
        )
        self.assertContains(promo_page, f'value="city:{self.city.pk}" selected')

        with translation.override("en"):
            product_page = self.client.get(reverse("product_detail", args=[product.pk]))
            self.assertContains(product_page, "Generate price post")
            self.assertContains(
                product_page,
                f"{reverse('post_generate')}?type=price&amp;product={product.pk}",
            )
            basket_page = self.client.get(reverse("basket_detail", args=[basket.pk]))
            self.assertContains(basket_page, "Generate basket post")
            dashboard = self.client.get(reverse("dashboard"))
            self.assertContains(dashboard, f"{reverse('post_generate')}?type=price")

        response = self.client.get(reverse("post_generate") + "?type=unknown")
        self.assertRedirects(response, reverse("dashboard"))
        self.assertIsNotNone(listing)
