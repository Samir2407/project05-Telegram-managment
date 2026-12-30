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
    ("Fergana", "#fergana"),
    ("Kokand", "#qoqon"),
)

# name, city, address, is_active, is_new
STORES = (
    ("Iskandar Market", "Fergana", "Mustaqillik 24", True, False),
    ("Fergana Plaza", "Fergana", "Al-Farg'oniy 12", True, False),
    ("Kokand Bazaar", "Kokand", "Turkiston 5", True, False),
    ("Qoqon Supermarket", "Kokand", "Istiqlol 77", True, True),
    ("Chorsu Mini Market", "Fergana", "Navoiy 31", False, False),
)

# name, size, unit, category, brand, base price in UZS
PRODUCTS = (
    ("Whole milk", "1", Unit.L, "Dairy", "Fergana Farm", 12000),
    ("Kefir", "0.5", Unit.L, "Dairy", "Fergana Farm", 9000),
    ("Sour cream", "0.4", Unit.KG, "Dairy", "Fergana Farm", 18000),
    ("Non", "1", Unit.PCS, "Grocery", None, 4000),
    ("Wheat flour", "1", Unit.KG, "Grocery", "Qoqon Foods", 8000),
    ("White rice", "1", Unit.KG, "Grocery", "Qoqon Foods", 15000),
    ("Sunflower oil", "1", Unit.L, "Grocery", "Qoqon Foods", 20000),
    ("Dried apricots", "0.5", Unit.KG, "Grocery", None, 40000),
    ("Green tea", "0.1", Unit.KG, "Beverages", "Valley", 25000),
    ("Black tea", "0.1", Unit.KG, "Beverages", "Valley", 28000),
    ("Drinking water", "1.5", Unit.L, "Beverages", "Valley", 3000),
    ("Apple juice", "1", Unit.L, "Beverages", "Fergana Farm", 15000),
    ("Laundry powder", "1", Unit.KG, "Household", "Valley", 18000),
    ("Dish soap", "0.5", Unit.L, "Household", "Valley", 10000),
    ("Hand soap", "0.3", Unit.L, "Household", "Fergana Farm", 8000),
)

DESCRIPTIONS = {
    "Dairy": "Locally produced and delivered fresh every morning.",
    "Grocery": "A pantry staple from the Fergana Valley.",
    "Beverages": "A popular choice for the whole family.",
    "Household": "An everyday essential for the home.",
}

PRICE_MULTIPLIERS = (
    Decimal("0.94"),
    Decimal("1.02"),
    Decimal("0.98"),
    Decimal("1.08"),
    Decimal("1.04"),
)

FEATURED_PRODUCTS = {"Whole milk", "White rice", "Green tea"}
HISTORY_DAYS = 90

BASKETS = (
    (
        "Weekly family basket",
        (
            ("Whole milk", 2),
            ("Non", 4),
            ("Wheat flour", 2),
            ("White rice", 1),
            ("Sunflower oil", 1),
            ("Green tea", 1),
            ("Laundry powder", 1),
            ("Hand soap", 2),
            ("Apple juice", 2),
            ("Kefir", 2),
        ),
    ),
    (
        "Breakfast basket",
        (
            ("Whole milk", 1),
            ("Non", 2),
            ("Green tea", 1),
            ("Dried apricots", 1),
            ("Sour cream", 1),
        ),
    ),
    (
        "Cleaning basket",
        (
            ("Laundry powder", 1),
            ("Dish soap", 2),
            ("Hand soap", 2),
        ),
    ),
)

# status, rubric, language, text, cities, stores, products, error, days ago
POSTS = (
    (
        Post.Status.PUBLISHED,
        Rubric.PROMO,
        Language.EN,
        "Weekend deals are live. Whole milk and white rice are cheaper at Iskandar Market "
        "and Fergana Plaza until Monday. Check the current prices before you shop.",
        ("Fergana", "Kokand"),
        ("Iskandar Market", "Fergana Plaza"),
        ("Whole milk", "White rice"),
        "",
        1,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.PRICE,
        Language.EN,
        "White rice prices across the valley this week: Qoqon Supermarket is the cheapest, "
        "while Fergana Plaza asks a little more. The full price history is on the product page.",
        ("Fergana", "Kokand"),
        ("Qoqon Supermarket", "Fergana Plaza"),
        ("White rice",),
        "",
        4,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.COMPARE,
        Language.EN,
        "Our weekly family basket now costs less at Kokand Bazaar. The basket includes milk, "
        "non, flour, rice, oil and a few household essentials.",
        ("Fergana", "Kokand"),
        ("Kokand Bazaar", "Iskandar Market"),
        ("Whole milk", "Non", "Wheat flour", "White rice"),
        "",
        9,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.REVIEW,
        Language.EN,
        "We compared three brands of green tea. Valley keeps its aroma best, and the price "
        "has stayed steady for the last month.",
        ("Fergana",),
        ("Fergana Plaza",),
        ("Green tea",),
        "",
        16,
    ),
    (
        Post.Status.PUBLISHED,
        Rubric.TIP,
        Language.EN,
        "A simple tip: keep dried apricots in a closed jar away from sunlight. "
        "They stay soft longer and keep their colour.",
        ("Kokand",),
        ("Kokand Bazaar",),
        ("Dried apricots",),
        "",
        24,
    ),
    (
        Post.Status.DRAFT,
        Rubric.NEWS,
        Language.EN,
        "A new Qoqon Supermarket branch is preparing to open. We will share the address "
        "and the first prices as soon as they are confirmed.",
        ("Kokand",),
        ("Qoqon Supermarket",),
        (),
        "",
        None,
    ),
    (
        Post.Status.DRAFT,
        Rubric.REVIEW,
        Language.EN,
        "Black tea comparison: we are still checking prices in Fergana and Kokand. "
        "The draft will be ready once the last store reports.",
        ("Fergana", "Kokand"),
        (),
        ("Black tea",),
        "",
        None,
    ),
    (
        Post.Status.FAILED,
        Rubric.NEWS,
        Language.EN,
        "Fergana Plaza has a new delivery service. Orders placed before noon arrive the same day.",
        ("Fergana",),
        ("Fergana Plaza",),
        (),
        "Telegram did not respond while publishing.",
        2,
    ),
    (
        Post.Status.FAILED,
        Rubric.PROMO,
        Language.EN,
        "Flash sale: 20% off household products today only.",
        ("Fergana", "Kokand"),
        ("Qoqon Supermarket",),
        ("Laundry powder", "Dish soap", "Hand soap"),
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
        for name, size, unit, category, brand, base_price in PRODUCTS:
            products.append(
                Product.objects.create(
                    name=name,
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

        def price_value(product_name, store_name, offset):
            product_index = p_index[product_name]
            store_index = s_index[store_name]
            swing = ((offset * 7 + product_index * 3 + store_index * 5) % 9) - 4
            base = bases[product_name] * PRICE_MULTIPLIERS[store_index]
            return (base * Decimal(100 + swing) / 100).quantize(Decimal("1"))

        for product in products:
            for store in stores:
                listing = listings[(product.name, store.name)]
                offsets = (
                    range(HISTORY_DAYS - 1, -1, -1) if product.name in FEATURED_PRODUCTS else (0,)
                )
                for offset in offsets:
                    listing.record_price(
                        price_value(product.name, store.name, offset),
                        starts_at=today - timedelta(days=offset),
                    )
                    Price.objects.filter(
                        listing=listing,
                        seq=listing.latest_price_seq,
                    ).update(recorded_at=now - timedelta(days=offset))

        # A few running promotions, one ending within 48 hours and one expired.
        promos = (
            ("Whole milk", "Iskandar Market", 3, -48, 20),
            ("White rice", "Fergana Plaza", 5, -72, 96),
            ("Green tea", "Qoqon Supermarket", 8, -24, None),
            ("Black tea", "Kokand Bazaar", 10, -240, -120),
        )
        for product_name, store_name, percent, starts_hours, ends_hours in promos:
            listing = listings[(product_name, store_name)]
            old_value = price_value(product_name, store_name, 0)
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
