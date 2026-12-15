# Catalog: the marketplace products in PostgreSQL

Rawan: database (`schema.sql`, `db.py`, `cli.py`). Sandy: reading the Kaggle data (`kaggle.py`).

## The product dict

The one thing that passes from `kaggle.read_styles()` to `db.upsert_products()`.
Hannah and Nouran use the same names.

| Field | Type | Can be None? | Example |
|---|---|---|---|
| `id` | int | no | `39386` |
| `name` | str | no | `"Peter England Men Party Blue Jeans"` |
| `brand` | str | no | `"Sahara Step"` |
| `gender` | str | no | `"Men"` (Men, Women, Unisex, Boys, Girls) |
| `item_type` | str | no | `"bottoms"` (one of the 11 types below) |
| `article_type` | str | no | `"Jeans"` |
| `color` | str | no (taken from the name when the CSV says `NA`) | `"Blue"` |
| `usage` | str | yes (54 products) | `"Casual"` |
| `season` | str | yes (21 products) | `"Summer"` |
| `price_egp` | int | no | `1790` |
| `in_stock` | bool | no | `True` |
| `image_path` | str | yes (5 products) | `"images/39386.jpg"` (relative to the Kaggle folder) |

## Reading the Kaggle data (`kaggle.py`)

Source: Kaggle "Fashion Product Images (Small)", unzipped so that
`data/fashion_product_images/styles.csv` and `data/fashion_product_images/images/` exist.

```python
from catalog.kaggle import read_styles
for product in read_styles("data/fashion_product_images"):
    ...
```

### Which rows are kept

`styles.csv` has 44,446 products. `read_styles` keeps **41,890**:

- **Broken lines are skipped (22).** Some names contain a comma, so the line has 11 or 12 values instead of 10.
- **Only fashion is kept.** `masterCategory` must be Apparel, Accessories or Footwear.
  Personal Care, Free Items, Sporting Goods and Home are skipped (2,534).
- `""` and `"NA"` become `None`. `image_path` is set only when `images/<id>.jpg` exists.
- **Colour is never empty**, because the database needs it. When `baseColour` is `NA`
  (6 Wrangler jeans), `colour_from_name` finds the colour written in the product name
  ("Wrangler Men Blue Texas Jeans" → Blue), trying longer colours first ("Navy Blue" before "Blue").
  A product with no colour in either place would be skipped (none in the real data).

### Item types

Our 11 item types are Polyvore's, so the recommendation model understands catalog products:
`tops, bottoms, all-body, outerwear, shoes, bags, accessories, jewellery, hats, scarves, sunglasses`.

The type is decided in this order (the first rule that matches wins):

1. **articleType exceptions:** Jackets, Blazers, Coats, Rain Jacket, Nehru Jackets, Waistcoat, Shrug → outerwear.
   Dresses, Jumpsuit, Rompers, Lehenga Choli, Suits, Tracksuits, Night suits, Nightdress, Baby Dolls, Bath Robe, Robe → all-body.
   Briefs, Boxers, Trunk, Shapewear, Lounge Pants, Lounge Shorts, Shorts → bottoms.
   Dupatta → scarves. Belts, Suspenders → accessories. Messenger Bag → bags.
2. **subCategory:** Topwear, Innerwear, Loungewear → tops. Bottomwear → bottoms. Dress, Saree, Apparel Set → all-body.
   Shoes, Sandal, Flip Flops → shoes. Bags → bags. Eyewear → sunglasses. Jewellery → jewellery.
   Headwear → hats. Scarves, Stoles, Mufflers → scarves. Socks → accessories.
3. **Fallback on masterCategory:** Apparel → tops, Footwear → shoes, Accessories → accessories
   (watches, wallets, ties, belts, cufflinks, gloves...).

Result on the full data: tops 15,675, shoes 9,219, accessories 5,573, bottoms 3,812, bags 3,065,
all-body 1,429, jewellery 1,079, sunglasses 1,073, scarves 362, outerwear 310, hats 293.

### Brands and prices (invented: the data has none)

Both are decided **only from the product id**, so the same product always gets the same brand
and price on every run and every laptop.

- **Brand:** 6 invented demo brands (not real companies): Nile Threads, Delta Denim, Sahara Step,
  Luxor Lane, Alex Atelier, Siwa Studio. `brand = BRANDS[id % 6]` (about 7,000 products each).
- **Price (EGP):** a believable range per article type in `ARTICLE_TYPE_PRICES`
  (for example Tshirts 350–900, Jeans 800–2,000, Watches 1,200–6,000); article types not listed
  use a default range per item type in `ITEM_TYPE_PRICES`. The price is
  `random.Random(id).randrange(low, high + 1, 10)`: a "random" number seeded with the id,
  so it never changes. We don't use `hash()`, which changes on every run for text.
  All prices are between 80 and 6,000 EGP and end in 0.

## Loading the database

Docker Desktop must be running (`docker compose up -d`).

```
python -m catalog.cli init-db                                       # create the tables
python -m catalog.cli load --kaggle data/fashion_product_images --limit 500   # quick try
python -m catalog.cli load --kaggle data/fashion_product_images     # everything: 41,890 products
```

`load` reads with `kaggle.read_styles` and saves with `db.upsert_products` in batches of 500,
printing progress. Running it again updates the same products instead of adding copies.

## Check it

```
python src/catalog/kaggle.py               # prints the counts above
python -m unittest discover -s tests       # no database needed: test_kaggle.py uses an 8-row fake CSV,
                                           # test_catalog_cli.py replaces the database with fakes
```
