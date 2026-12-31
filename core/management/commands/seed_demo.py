import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone

from core.models import (
    Basket,
    BasketItem,
    Brand,
    Category,
    City,
    Language,
    Listing,
    Post,
    Price,
    Product,
    Rubric,
    Store,
    Unit,
)

CITIES = (
    ("Farğona", "#farğona"),
    ("Qöqon", "#qöqon"),
)

# name, city, address, is_active, is_new
STORES = (
    ("Iskandar Bozori", "Farğona", "Mustaqillik 24", True, False),
    ("Farğona Markazi", "Farğona", "Al-Farğoniy 12", True, False),
    ("Qöqon Bozori", "Qöqon", "Turkiston 5", True, False),
    ("Qöqon Supermarketi", "Qöqon", "Istiqlol 77", True, True),
    ("Çorsu Mini Bozori", "Farğona", "Navoiy 31", False, False),
)

# name, size, unit, category, brand, base price in UZS, Russian name
PRODUCTS = (
    ("Sut", "1", Unit.L, "Sut mahsulotlari", "Farğona Dehqon", 12000, "Молоко"),
    ("Kefir", "0.5", Unit.L, "Sut mahsulotlari", "Farğona Dehqon", 9000, "Кефир"),
    ("Smetana", "0.4", Unit.KG, "Sut mahsulotlari", "Farğona Dehqon", 18000, "Сметана"),
    ("Non", "1", Unit.PCS, "Oziq-ovqat", None, 4000, "Хлеб"),
    ("Buğdoy uni", "1", Unit.KG, "Oziq-ovqat", "Qöqon Oziq", 8000, "Пшеничная мука"),
    ("Oq guruch", "1", Unit.KG, "Oziq-ovqat", "Qöqon Oziq", 15000, "Белый рис"),
    ("Kungaboqar yoği", "1", Unit.L, "Oziq-ovqat", "Qöqon Oziq", 20000, "Подсолнечное масло"),
    ("Quritilgan örik", "0.5", Unit.KG, "Oziq-ovqat", None, 40000, "Курага"),
    ("Kök çoy", "0.1", Unit.KG, "Ichimliklar", "Vodiy", 25000, "Зелёный чай"),
    ("Qora çoy", "0.1", Unit.KG, "Ichimliklar", "Vodiy", 28000, "Чёрный чай"),
    ("Ichimlik suvi", "1.5", Unit.L, "Ichimliklar", "Vodiy", 3000, "Питьевая вода"),
    ("Olma şarbati", "1", Unit.L, "Ichimliklar", "Farğona Dehqon", 15000, "Яблочный сок"),
    ("Kir yuviş kukuni", "1", Unit.KG, "Uy kimyosi", "Vodiy", 18000, "Стиральный порошок"),
    (
        "Idiş yuviş vositasi",
        "0.5",
        Unit.L,
        "Uy kimyosi",
        "Vodiy",
        10000,
        "Средство для мытья посуды",
    ),
    ("Qöl sovuni", "0.3", Unit.L, "Uy kimyosi", "Farğona Dehqon", 8000, "Жидкое мыло"),
)

DESCRIPTIONS = {
    "Sut mahsulotlari": "Mahalliy ishlab çiqarilgan, har kuni ertalab yangi yetkazib beriladi.",
    "Oziq-ovqat": "Farğona vodiysi oşxonasining asosiy mahsuloti.",
    "Ichimliklar": "Butun oila uchun maşhur tanlov.",
    "Uy kimyosi": "Uy uchun kundalik zarur mahsulot.",
}

PRICE_MULTIPLIERS = (
    Decimal("0.94"),
    Decimal("1.02"),
    Decimal("0.98"),
    Decimal("1.08"),
    Decimal("1.04"),
)

HISTORY_DAYS = 90

BASKETS = (
    (
        "Haftalik oila savati",
        (
            ("Sut", 2),
            ("Non", 4),
            ("Buğdoy uni", 2),
            ("Oq guruch", 1),
            ("Kungaboqar yoği", 1),
            ("Kök çoy", 1),
            ("Kir yuviş kukuni", 1),
            ("Qöl sovuni", 2),
            ("Olma şarbati", 2),
            ("Kefir", 2),
        ),
    ),
    (
        "Nonuşta savati",
        (
            ("Sut", 1),
            ("Non", 2),
            ("Kök çoy", 1),
            ("Quritilgan örik", 1),
            ("Smetana", 1),
        ),
    ),
    (
        "Tozalaş savati",
        (
            ("Kir yuviş kukuni", 1),
            ("Idiş yuviş vositasi", 2),
            ("Qöl sovuni", 2),
        ),
    ),
)

# status, rubric, language, text, cities, stores, products, error, days ago
POSTS = (
    (
        Post.Status.PUBLISHED,
        Rubric.PROMO,
        Language.UZ,
        "Hafta oxiri chegirmalari boshlandi. Sut va Oq guruch Iskandar Bozori va "
        "Farğona Markazida dushanbagacha arzonroq. Xarid qilishdan oldin joriy "
        "narxlarni tekshiring.",
        ("Farğona", "Qöqon"),
        ("Iskandar Bozori", "Farğona Markazi"),
        ("Sut", "Oq guruch"),
        "",
        1,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.PRICE,
        Language.UZ,
        "Oq guruch narxlari bu hafta vodiy bo'ylab: Qöqon Supermarketi eng arzon, "
        "Farğona Markazi esa biroz qimmatroq. To'liq narx tarixi mahsulot sahifasida.",
        ("Farğona", "Qöqon"),
        ("Qöqon Supermarketi", "Farğona Markazi"),
        ("Oq guruch",),
        "",
        4,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.COMPARE,
        Language.UZ,
        "Haftalik oila savati endi Qöqon Bozorida arzonroq. Savatga sut, non, buğdoy "
        "uni, oq guruch, kungaboqar yoği va bir necha uy buyumlari kiradi.",
        ("Farğona", "Qöqon"),
        ("Qöqon Bozori", "Iskandar Bozori"),
        ("Sut", "Non", "Buğdoy uni", "Oq guruch"),
        "",
        9,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.REVIEW,
        Language.UZ,
        "Biz Kök çoyning uchta brendini solishtirdik. Vodiy hidi eng yaxshi saqlanadi, "
        "narxi esa oxirgi oy davomida barqaror qoldi.",
        ("Farğona",),
        ("Farğona Markazi",),
        ("Kök çoy",),
        "",
        16,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.TIP,
        Language.UZ,
        "Oddiy maslahat: quritilgan örikni quyosh nuridan uzoqda, yopiq idishda saqlang. "
        "Ular uzoqroq yumshoq va rangini saqlab qoladi.",
        ("Qöqon",),
        ("Qöqon Bozori",),
        ("Quritilgan örik",),
        "",
        24,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.PROMO,
        Language.UZ,
        "Sut Iskandar Bozorida ertagacha chegirmada. Chegirma tez tugaydi, xarid "
        "qilishdan oldin joriy narxni tekshiring.",
        ("Farğona",),
        ("Iskandar Bozori",),
        ("Sut",),
        "",
        2,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.NEWS,
        Language.UZ,
        "Qöqon Bozori endi ish kunlari bir soat ertaroq ochiladi. Dökon yangi ish "
        "vaqti bilan katalogda ko'rsatilgan.",
        ("Qöqon",),
        ("Qöqon Bozori",),
        (),
        "",
        6,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.PROMO,
        Language.UZ,
        "Oq guruch Farğona Markazida 5% arzonroq, Kök çoy esa bu hafta Qöqon "
        "Supermarketida chegirmada.",
        ("Farğona", "Qöqon"),
        ("Farğona Markazi", "Qöqon Supermarketi"),
        ("Oq guruch", "Kök çoy"),
        "",
        14,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.PRICE,
        Language.UZ,
        "Kök çoy narxlari bu oy vodiy bo'ylab barqaror qoldi. Hozirda eng past "
        "narx Qöqon Supermarketida.",
        ("Farğona", "Qöqon"),
        ("Qöqon Supermarketi",),
        ("Kök çoy",),
        "",
        21,
    ),
    (
        Post.Status.DRAFT,
        Rubric.NEWS,
        Language.UZ,
        "Qöqon Supermarketining yangi filiali ochilishga tayyorlanmoqda. Manzil va "
        "birinchi narxlarni tasdiqlangan zahoti ulashamiz.",
        ("Qöqon",),
        ("Qöqon Supermarketi",),
        (),
        "",
        None,
    ),
    (
        Post.Status.DRAFT,
        Rubric.REVIEW,
        Language.UZ,
        "Qora çoy solishtiruv: Farğona va Qöqondagi narxlarni hali tekshirmoqdamiz. "
        "Oxirgi dökon ma'lumot bergach, qoralama tayyor bo'ladi.",
        ("Farğona", "Qöqon"),
        (),
        ("Qora çoy",),
        "",
        None,
    ),
    (
        Post.Status.FAILED,
        Rubric.NEWS,
        Language.UZ,
        "Farğona Markazi endi yetkazib berish xizmatiga ega. Tushdan oldin berilgan "
        "buyurtmalar shu kuni yetib boradi.",
        ("Farğona",),
        ("Farğona Markazi",),
        (),
        "Telegram did not respond while publishing.",
        2,
    ),
    (
        Post.Status.FAILED,
        Rubric.PROMO,
        Language.UZ,
        "Tezkor chegirma: bugun faqat uy kimyosi mahsulotlariga 20% arzonlik.",
        ("Farğona", "Qöqon"),
        ("Qöqon Supermarketi",),
        ("Kir yuviş kukuni", "Idiş yuviş vositasi", "Qöl sovuni"),
        "The worker was restarted before publishing.",
        6,
    ),
)

SEEDED_MODELS = (
    City,
    Category,
    Brand,
    Product,
    Store,
    Listing,
    Price,
    Basket,
    BasketItem,
    Post,
)


class Command(BaseCommand):
    help = "Create a self-contained demo dataset in an empty database."

    def handle(self, *args, **options):
        try:
            existing = [
                str(model._meta.verbose_name_plural)
                for model in SEEDED_MODELS
                if model.objects.exists()
            ]
        except (OperationalError, ProgrammingError) as error:
            raise CommandError(
                "Database is not migrated. Run `python manage.py migrate` first."
            ) from error
        if existing:
            raise CommandError(
                "seed_demo only runs on an empty database; found existing data in: "
                + ", ".join(existing)
                + ". Use a fresh database instead."
            )

        with transaction.atomic():
            self._seed()

        self.stdout.write(self.style.SUCCESS("Demo data created."))

    def _seed(self):
        now = timezone.now()
        today = timezone.localdate()

        cities = {name: City.objects.create(name=name, hashtag=tag) for name, tag in CITIES}

        categories = {
            name: Category.objects.create(name=name)
            for name in dict.fromkeys(product[3] for product in PRODUCTS)
        }
        brands = {
            name: Brand.objects.create(name=name)
            for name in dict.fromkeys(product[4] for product in PRODUCTS if product[4])
        }

        stores = [
            Store.objects.create(
                name=name,
                city=cities[city_name],
                address=address,
                is_active=is_active,
                is_new=is_new,
            )
            for name, city_name, address, is_active, is_new in STORES
        ]

        products = []
        bases = {}
        for name, size, unit, category, brand, base_price, name_ru in PRODUCTS:
            products.append(
                Product.objects.create(
                    name=name,
                    name_ru=name_ru,
                    size=Decimal(size),
                    unit=unit,
                    category=categories[category],
                    brand=brands.get(brand),
                    description=DESCRIPTIONS[category],
                )
            )
            bases[name] = Decimal(base_price)

        p_index = {product.name: index for index, product in enumerate(products)}
        s_index = {store.name: index for index, store in enumerate(stores)}
        listings = {}

        for product in products:
            for store in stores:
                listing = Listing.objects.create(product=product, store=store, is_active=True)
                listings[(product.name, store.name)] = listing

        def add_price(listing, value, offset, recorded_offset):
            listing.record_price(value, starts_at=today - timedelta(days=offset))
            Price.objects.filter(
                listing=listing,
                seq=listing.latest_price_seq,
            ).update(recorded_at=now - timedelta(days=recorded_offset))

        def seed_history(listing, base_price, store_index, rng):
            value = (base_price * PRICE_MULTIPLIERS[store_index]).quantize(Decimal("1"))
            low = (value * Decimal("0.9")).quantize(Decimal("1"))
            high = (value * Decimal("1.1")).quantize(Decimal("1"))
            for offset in range(HISTORY_DAYS - 1, -1, -1):
                if offset < HISTORY_DAYS - 1:
                    swing = Decimal(rng.choice((-5, -3, -2, 2, 3, 5))) / 1000
                    value = min(max((value * (1 + swing)).quantize(Decimal("1")), low), high)
                add_price(listing, value, offset, offset + rng.randint(0, 5))
            return value

        rng = random.Random(20261231)
        current_prices = {}
        for product in products:
            for store in stores:
                listing = listings[(product.name, store.name)]
                current_prices[(product.name, store.name)] = seed_history(
                    listing,
                    bases[product.name],
                    s_index[store.name],
                    rng,
                )

        # A few running promotions, one ending within 48 hours and one expired.
        promos = (
            ("Sut", "Iskandar Bozori", 3, -48, 20),
            ("Oq guruch", "Farğona Markazi", 5, -72, 96),
            ("Kök çoy", "Qöqon Supermarketi", 8, -24, None),
            ("Qora çoy", "Qöqon Bozori", 10, -240, -120),
        )
        for product_name, store_name, percent, starts_hours, ends_hours in promos:
            listing = listings[(product_name, store_name)]
            old_value = current_prices[(product_name, store_name)]
            listing.record_promo(
                value=(old_value * Decimal(100 - percent) / 100).quantize(Decimal("1")),
                old_value=old_value,
                starts_at=now + timedelta(hours=starts_hours),
                ends_at=now + timedelta(hours=ends_hours) if ends_hours is not None else None,
            )

        for basket_name, items in BASKETS:
            basket = Basket.objects.create(name=basket_name)
            BasketItem.objects.bulk_create(
                [
                    BasketItem(
                        basket=basket,
                        product=products[p_index[product_name]],
                        quantity=quantity,
                    )
                    for product_name, quantity in items
                ]
            )

        for (
            status,
            rubric,
            language,
            text,
            city_names,
            store_names,
            product_names,
            error,
            days_ago,
        ) in POSTS:
            when = now - timedelta(days=days_ago) if days_ago is not None else None
            post = Post.objects.create(
                status=status,
                rubric=rubric.value,
                language=language.value,
                text=text,
                scheduled_at=when,
                published_at=when if status == Post.Status.PUBLISHED else None,
                error=error,
            )
            post.cities.set([cities[name] for name in city_names])
            post.stores.set([stores[s_index[name]] for name in store_names])
            post.products.set([products[p_index[name]] for name in product_names])
