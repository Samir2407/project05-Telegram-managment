/* PLUG — replace this module with the real database read when it exists.
   The screen asks for no more than these shapes: a product owns its listings,
   and a listing points at a store by id. Names mirror the SQL columns so there
   is only one vocabulary between the table and the screen.

   `photo` is a URL (or null). No image is requested while the table renders —
   the peek card is the only place a photo is loaded, and only when opened. */

const hoursAgo = (days, hours = 0) =>
  new Date(Date.now() - days * 86_400_000 - hours * 3_600_000).toISOString();

const daysAhead = (days) =>
  new Date(Date.now() + days * 86_400_000).toISOString();

export const STORES = [
  {
    id: 'store-makro',
    name: 'Makro',
    city: 'Tashkent',
    address: 'Chilonzor 19, blok 4',
    map_url: 'https://www.google.com/maps/search/?api=1&query=Makro+Chilonzor+Tashkent',
    is_active: true,
  },
  {
    id: 'store-korzinka',
    name: 'Korzinka',
    city: 'Tashkent',
    address: 'Yunusobod 4, kvartal 12',
    map_url: 'https://www.google.com/maps/search/?api=1&query=Korzinka+Yunusobod+Tashkent',
    is_active: true,
  },
  {
    id: 'store-havas',
    name: 'Havas',
    city: 'Samarkand',
    address: 'Registon ko‘chasi 8',
    map_url: 'https://www.google.com/maps/search/?api=1&query=Havas+Registon+Samarkand',
    is_active: true,
  },
  {
    id: 'store-anhor',
    name: 'Anhor',
    city: 'Tashkent',
    address: 'Mirobod 6',
    map_url: 'https://www.google.com/maps/search/?api=1&query=Anhor+Mirobod+Tashkent',
    is_active: true,
  },
  {
    id: 'store-buxoro',
    name: 'Buxoro Market',
    city: 'Bukhara',
    address: 'Mustaqillik 21',
    map_url: 'https://www.google.com/maps/search/?api=1&query=Buxoro+Market+Mustaqillik+Bukhara',
    is_active: true,
  },
];

export const PRODUCTS = [
  {
    id: 'product-rice-lazer',
    name_uz: 'Oq guruch «Lazer»',
    name_ru: 'Рис белый «Лазер»',
    unit: 'kg',
    listings: [
      {
        id: 'listing-rice-makro',
        store_id: 'store-makro',
        price: 18_500,
        promo: null,
        category: 'Groceries',
        brand: 'Lazer',
        description:
          'Long-grain rice, cleaned and sorted in Bukhara. Packed in 1 kg paper bags; the lot number sits on the seam of every bag.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(1, 2),
      },
      {
        id: 'listing-rice-korzinka',
        store_id: 'store-korzinka',
        price: 19_200,
        promo: { value: 17_400, old_value: 19_200, ends_at: daysAhead(6) },
        category: 'Groceries',
        brand: 'Lazer',
        description:
          'Same mill lot, repacked for the Korzinka shelf. The promo runs through the end of the week or while the pallet lasts.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(0, 5),
      },
    ],
  },
  {
    id: 'product-oil-oltin',
    name_uz: 'Kungaboqar yog‘i «Oltin tomchi»',
    name_ru: 'Масло подсолнечное «Олтин томчи»',
    unit: 'l',
    listings: [
      {
        id: 'listing-oil-makro',
        store_id: 'store-makro',
        price: 27_500,
        promo: { value: 24_900, old_value: 27_500, ends_at: daysAhead(10) },
        category: 'Oils',
        brand: 'Oltin tomchi',
        description:
          'Cold-pressed sunflower oil in a 1 L glass bottle. Store away from direct sun; the pressing date is printed on the back label.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(2),
      },
      {
        id: 'listing-oil-havas',
        store_id: 'store-havas',
        price: 28_900,
        promo: null,
        category: 'Oils',
        brand: 'Oltin tomchi',
        description:
          'Second shipment for the Samarkand region. Sold as a single bottle or in a six-bottle carry pack at the counter.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(4, 3),
      },
      {
        id: 'listing-oil-anhor',
        store_id: 'store-anhor',
        price: 26_800,
        promo: null,
        category: 'Oils',
        brand: 'Oltin tomchi',
        description:
          'Kept in the dry aisle. The store stopped reordering this line in September; the remaining stock is still priced.',
        photo: null,
        is_active: false,
        updated_at: hoursAgo(21),
      },
    ],
  },
  {
    id: 'product-sugar-nur',
    name_uz: 'Qand «Nur»',
    name_ru: 'Сахар «Нур»',
    unit: 'kg',
    listings: [
      {
        id: 'listing-sugar-korzinka',
        store_id: 'store-korzinka',
        price: 14_200,
        promo: null,
        category: 'Pantry',
        brand: 'Nur',
        description:
          'Refined white sugar in 1 kg bags. Bags are stacked by lot, with the newest delivery at the back of the shelf.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(1, 8),
      },
      {
        id: 'listing-sugar-buxoro',
        store_id: 'store-buxoro',
        price: 13_600,
        promo: { value: 12_800, old_value: 13_600, ends_at: daysAhead(4) },
        category: 'Pantry',
        brand: 'Nur',
        description:
          'Local delivery, sold by the bag. A short promo is running for the market’s weekend buyers.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(0, 3),
      },
    ],
  },
  {
    id: 'product-flour-buxoro',
    name_uz: 'Oliy nav un «Buxoro»',
    name_ru: 'Мука высшего сорта «Бухара»',
    unit: 'kg',
    listings: [
      {
        id: 'listing-flour-havas',
        store_id: 'store-havas',
        price: 9_800,
        promo: null,
        category: 'Pantry',
        brand: 'Buxoro',
        description:
          'Stone-milled wheat flour, 1 kg paper sack. Best before date is stamped on the bottom fold.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(3, 6),
      },
      {
        id: 'listing-flour-buxoro',
        store_id: 'store-buxoro',
        price: 9_400,
        promo: null,
        category: 'Pantry',
        brand: 'Buxoro',
        description:
          'Milled in the region and sold directly from the market stall. Price includes the paper sack.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(6),
      },
    ],
  },
  {
    id: 'product-tea-toshkent',
    name_uz: 'Qora choy «Toshkent»',
    name_ru: 'Чай чёрный «Ташкент»',
    unit: 'pack',
    listings: [
      {
        id: 'listing-tea-makro',
        store_id: 'store-makro',
        price: 21_900,
        promo: { value: 18_900, old_value: 21_900, ends_at: daysAhead(8) },
        category: 'Beverages',
        brand: 'Toshkent',
        description:
          '100 g loose-leaf tin, sealed. The promo stack sits at the end of the tea aisle, not in the usual shelf slot.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(2, 5),
      },
      {
        id: 'listing-tea-korzinka',
        store_id: 'store-korzinka',
        price: 22_500,
        promo: null,
        category: 'Beverages',
        brand: 'Toshkent',
        description:
          'Second lot of the season. Tins are sold individually; gift wrapping is available at the service desk.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(7),
      },
      {
        id: 'listing-tea-anhor',
        store_id: 'store-anhor',
        price: 20_900,
        promo: null,
        category: 'Beverages',
        brand: 'Toshkent',
        description:
          'Stock moved from the old display. The shelf label still shows the pre-September price, so check the till.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(9, 1),
      },
    ],
  },
  {
    id: 'product-apple-golden',
    name_uz: 'Olma «Golden»',
    name_ru: 'Яблоки «Голден»',
    unit: 'kg',
    listings: [
      {
        id: 'listing-apple-buxoro',
        store_id: 'store-buxoro',
        price: 17_500,
        promo: null,
        category: 'Produce',
        brand: 'Golden',
        description:
          'Fresh delivery from the Samarkand orchards, sorted by size. Sold loose from the produce counter.',
        photo: null,
        is_active: true,
        updated_at: hoursAgo(0, 7),
      },
    ],
  },
  {
    id: 'product-potato-young',
    name_uz: 'Kartoshka «Yangi»',
    name_ru: 'Картофель молодой',
    unit: 'kg',
    listings: [],
  },
];
