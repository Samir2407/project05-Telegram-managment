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
    ("Rışton", "#rışton"),
)

# name, city, address, is_active, is_new
STORES = (
    ("Iskandar Bozori", "Farğona", "Mustaqillik 24", True, False),
    ("Farğona Markazi", "Farğona", "Al-Farğoniy 12", True, False),
    ("Qöqon Bozori", "Qöqon", "Turkiston 5", True, False),
    ("Qöqon Supermarketi", "Qöqon", "Istiqlol 77", True, True),
    ("Çorsu Mini Bozori", "Farğona", "Navoiy 31", False, False),
    ("Rışton Dehqon Bozori", "Rışton", "Navoiy 9", True, False),
    ("Rışton Markazi", "Rışton", "Mustaqillik 45", True, True),
    ("Qöqon Markazi", "Qöqon", "Istiqlol 12", True, False),
)

# name, size, unit, category, brand, base price in UZS, Russian name
PRODUCTS = (
    ("Sut", "1", Unit.L, "Sut mahsulotlari", "Farğona Dehqon", 12000, "Молоко"),
    ("Kefir", "0.5", Unit.L, "Sut mahsulotlari", "Farğona Dehqon", 9000, "Кефир"),
    ("Smetana", "0.4", Unit.KG, "Sut mahsulotlari", "Farğona Dehqon", 18000, "Сметана"),
    ("Non", "1", Unit.PCS, "Oziq-ovqat", None, 4000, "Хлеб"),
    ("Buğdoy uni", "1", Unit.KG, "Oziq-ovqat", "Qöqon Oziq", 8000, "Пшеничная мука"),
    ("Oq guruç", "1", Unit.KG, "Oziq-ovqat", "Qöqon Oziq", 15000, "Белый рис"),
    ("Kungaboqar yoği", "1", Unit.L, "Oziq-ovqat", "Qöqon Oziq", 20000, "Подсолнечное масло"),
    ("Quritilgan örik", "0.5", Unit.KG, "Oziq-ovqat", None, 40000, "Курага"),
    ("Kök çoy", "0.1", Unit.KG, "Içimliklar", "Vodiy", 25000, "Зелёный чай"),
    ("Qora çoy", "0.1", Unit.KG, "Içimliklar", "Vodiy", 28000, "Чёрный чай"),
    ("Içimlik suvi", "1.5", Unit.L, "Içimliklar", "Vodiy", 3000, "Питьевая вода"),
    ("Olma şarbati", "1", Unit.L, "Içimliklar", "Farğona Dehqon", 15000, "Яблочный сок"),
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
    ("Tvorog", "0.2", Unit.KG, "Sut mahsulotlari", "Farğona Dehqon", 16000, "Творог"),
    ("Qaymoq", "0.2", Unit.L, "Sut mahsulotlari", "Farğona Dehqon", 14000, "Сливки"),
    ("Pişloq", "0.3", Unit.KG, "Sut mahsulotlari", "Farğona Dehqon", 42000, "Сыр"),
    ("Tuxum", "10", Unit.PCS, "Oziq-ovqat", None, 18000, "Яйца"),
    ("Makaron", "0.5", Unit.KG, "Oziq-ovqat", "Qöqon Oziq", 9000, "Макароны"),
    ("Moş", "1", Unit.KG, "Oziq-ovqat", "Qöqon Oziq", 14000, "Маш"),
    ("Loviya", "1", Unit.KG, "Oziq-ovqat", "Qöqon Oziq", 18000, "Фасоль"),
    ("Şakar", "1", Unit.KG, "Oziq-ovqat", "Qöqon Oziq", 13000, "Сахар"),
    ("Limonad", "1", Unit.L, "Içimliklar", "Vodiy", 12000, "Лимонад"),
    ("Qaraqat şarbati", "1", Unit.L, "Içimliklar", "Farğona Dehqon", 17000, "Смородиновый сок"),
    ("Şampun", "0.4", Unit.L, "Uy kimyosi", "Vodiy", 22000, "Шампунь"),
    ("Şokolad", "0.1", Unit.KG, "Şirinliklar", "Qöqon Oziq", 25000, "Шоколад"),
    ("Peçenye", "0.3", Unit.KG, "Şirinliklar", "Qöqon Oziq", 16000, "Печенье"),
    ("Murabbo", "0.5", Unit.KG, "Şirinliklar", None, 22000, "Варенье"),
    ("Halva", "0.3", Unit.KG, "Şirinliklar", "Vodiy", 28000, "Халва"),
)

DESCRIPTIONS = {
    "Sut mahsulotlari": "Mahalliy işlab çiqarilgan, har kuni ertalab yangi yetkazib beriladi.",
    "Oziq-ovqat": "Farğona vodiysi oşxonasining asosiy mahsuloti.",
    "Içimliklar": "Butun oila uçun maşhur tanlov.",
    "Uy kimyosi": "Uy uçun kundalik zarur mahsulot.",
    "Şirinliklar": "Bayram va kundalik çoy damlaş uçun şirin taomlar.",
}

PRICE_MULTIPLIERS = (
    Decimal("0.94"),
    Decimal("1.02"),
    Decimal("0.98"),
    Decimal("1.08"),
    Decimal("1.04"),
    Decimal("0.96"),
    Decimal("1.06"),
    Decimal("1.00"),
)

HISTORY_DAYS = 90

BASKETS = (
    (
        "Haftalik oila savati",
        (
            ("Sut", 2),
            ("Non", 4),
            ("Buğdoy uni", 2),
            ("Oq guruç", 1),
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
        "Hafta oxiri çegirmalari başlandi. Sut va Oq guruç Iskandar Bozori va "
        "Farğona Markazida duşanbagaça arzonroq. Xarid qilişdan oldin joriy "
        "narxlarni tekşiring.",
        ("Farğona", "Qöqon"),
        ("Iskandar Bozori", "Farğona Markazi"),
        ("Sut", "Oq guruç"),
        "",
        1,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.PRICE,
        Language.UZ,
        "Oq guruç narxlari bu hafta vodiy böylab: Qöqon Supermarketi eng arzon, "
        "Farğona Markazi esa biroz qimmatroq. Töliq narx tarixi mahsulot sahifasida.",
        ("Farğona", "Qöqon"),
        ("Qöqon Supermarketi", "Farğona Markazi"),
        ("Oq guruç",),
        "",
        4,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.COMPARE,
        Language.UZ,
        "Haftalik oila savati endi Qöqon Bozorida arzonroq. Savatga sut, non, buğdoy "
        "uni, oq guruç, kungaboqar yoği va bir neça uy buyumlari kiradi.",
        ("Farğona", "Qöqon"),
        ("Qöqon Bozori", "Iskandar Bozori"),
        ("Sut", "Non", "Buğdoy uni", "Oq guruç"),
        "",
        9,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.REVIEW,
        Language.UZ,
        "Biz Kök çoyning uçta brendini soliştirdik. Vodiy hidi eng yaxşi saqlanadi, "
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
        "Oddiy maslahat: quritilgan örikni quyoş nuridan uzoqda, yopiq idişda saqlang. "
        "Ular uzoqroq yumşoq va rangini saqlab qoladi.",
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
        "Sut Iskandar Bozorida ertagaça çegirmada. Çegirma tez tugaydi, xarid "
        "qilişdan oldin joriy narxni tekşiring.",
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
        "Qöqon Bozori endi iş kunlari bir soat ertaroq oçiladi. Dökon yangi iş "
        "vaqti bilan katalogda körsatilgan.",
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
        "Oq guruç Farğona Markazida 5% arzonroq, Kök çoy esa bu hafta Qöqon "
        "Supermarketida çegirmada.",
        ("Farğona", "Qöqon"),
        ("Farğona Markazi", "Qöqon Supermarketi"),
        ("Oq guruç", "Kök çoy"),
        "",
        14,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.PRICE,
        Language.UZ,
        "Kök çoy narxlari bu oy vodiy böylab barqaror qoldi. Hozirda eng past "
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
        "Qöqon Supermarketining yangi filiali oçilişga tayyorlanmoqda. Manzil va "
        "birinçi narxlarni tasdiqlangan zahoti ulaşamiz.",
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
        "Qora çoy soliştiruv: Farğona va Qöqondagi narxlarni hali tekşirmoqdamiz. "
        "Oxirgi dökon ma'lumot bergaç, qoralama tayyor böladi.",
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
        "Farğona Markazi endi yetkazib beriş xizmatiga ega. Tuşdan oldin berilgan "
        "buyurtmalar şu kuni yetib boradi.",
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
        "Tezkor çegirma: bugun faqat uy kimyosi mahsulotlariga 20% arzonlik.",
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

        def seed_history(listing, base_price, store_index, rng):
            value = (base_price * PRICE_MULTIPLIERS[store_index]).quantize(Decimal("1"))
            low = (value * Decimal("0.9")).quantize(Decimal("1"))
            high = (value * Decimal("1.1")).quantize(Decimal("1"))
            prices = []
            for seq, offset in enumerate(range(HISTORY_DAYS - 1, -1, -1), start=1):
                if offset < HISTORY_DAYS - 1:
                    swing = Decimal(rng.choice((-5, -3, -2, 2, 3, 5))) / 1000
                    value = min(max((value * (1 + swing)).quantize(Decimal("1")), low), high)
                prices.append(
                    Price(
                        listing=listing,
                        seq=seq,
                        value_uzs=value,
                        starts_at=today - timedelta(days=offset),
                        recorded_at=now - timedelta(days=offset + rng.randint(0, 5)),
                    )
                )
            Price.objects.bulk_create(prices)
            listing.latest_price_seq = len(prices)
            listing.save(update_fields=["latest_price_seq", "updated_at"])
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
            ("Oq guruç", "Farğona Markazi", 5, -72, 96),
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
