"""Read the Kaggle Fashion Product Images (Small) dataset into product dicts."""
import csv
import re
import random
from pathlib import Path

# The 3 big groups that are fashion. Everything else (Personal Care, Free Items, Sporting Goods, Home) is not sold by our marketplace.
FASHION_CATEGORIES = {"Apparel", "Accessories", "Footwear"}

# A good line in styles.csv has exactly 10 values.
NUM_COLUMNS = 10

# Values in the CSV that mean "we don't know".
EMPTY_VALUES = {"", "NA"}

# Our 11 item types are the same as Polyvore's, so the recommendation model (trained on Polyvore outfits) understands every catalog product.
ITEM_TYPES = {"tops", "bottoms", "all-body", "outerwear", "shoes", "bags",
              "accessories", "jewellery", "hats", "scarves", "sunglasses"}

# Step 1: most products get their type from the Kaggle subCategory.
SUB_CATEGORY_TYPES = {
    # Apparel
    "Topwear": "tops",
    "Bottomwear": "bottoms",
    "Dress": "all-body",
    "Saree": "all-body",
    "Apparel Set": "all-body",
    "Innerwear": "tops",                  
    "Loungewear and Nightwear": "tops",   
    "Socks": "accessories",
    "Shoes": "shoes",
    "Sandal": "shoes",
    "Flip Flops": "shoes",
    "Bags": "bags",
    "Eyewear": "sunglasses",
    "Jewellery": "jewellery",
    "Headwear": "hats",
    "Scarves": "scarves",
    "Stoles": "scarves",
    "Mufflers": "scarves",
}

# Step 2: some articleTypes need a different type than their subCategory.
# For example Kaggle puts jackets in Topwear, but for styling they are outerwear.
ARTICLE_TYPE_TYPES = {
    "Jackets": "outerwear", "Blazers": "outerwear", "Coats": "outerwear",
    "Rain Jacket": "outerwear", "Nehru Jackets": "outerwear",
    "Waistcoat": "outerwear", "Shrug": "outerwear",
    "Dresses": "all-body", "Jumpsuit": "all-body", "Rompers": "all-body",
    "Lehenga Choli": "all-body", "Suits": "all-body", "Tracksuits": "all-body",
    "Night suits": "all-body", "Nightdress": "all-body", "Baby Dolls": "all-body",
    "Bath Robe": "all-body", "Robe": "all-body",
    "Briefs": "bottoms", "Boxers": "bottoms", "Trunk": "bottoms",
    "Shapewear": "bottoms", "Lounge Pants": "bottoms", "Lounge Shorts": "bottoms",
    "Shorts": "bottoms",
    "Dupatta": "scarves",
    "Belts": "accessories", "Suspenders": "accessories",
    "Messenger Bag": "bags",
}

# Step 3: anything not listed above falls back on its masterCategory (watches, belts, ties, wallets, gloves... become "accessories").
MASTER_CATEGORY_TYPES = {"Apparel": "tops", "Footwear": "shoes",
                         "Accessories": "accessories"}


def item_type(master_category, sub_category, article_type):
    """Map Kaggle's three category columns to one of our 11 ITEM_TYPES."""
    if article_type in ARTICLE_TYPE_TYPES:
        return ARTICLE_TYPE_TYPES[article_type]
    if sub_category in SUB_CATEGORY_TYPES:
        return SUB_CATEGORY_TYPES[sub_category]
    return MASTER_CATEGORY_TYPES[master_category]


# =================Brands and prices=========================
# The Kaggle data has no brands or prices, so we invent believable demo ones.
# Rule: everything is decided from the product id, so the same product always
# gets the same brand and price on every run and every laptop.

# 6 invented demo brands 
BRANDS = ["Nile Threads", "Delta Denim", "Sahara Step", "Luxor Lane",
          "Alex Atelier", "Siwa Studio"]

# Price ranges in Egyptian pounds (min, max) for the most common article types.
ARTICLE_TYPE_PRICES = {
    "Tshirts": (350, 900), "Shirts": (500, 1300), "Tops": (350, 1000),
    "Kurtas": (500, 1500), "Kurtis": (400, 1200), "Tunics": (450, 1200),
    "Sweatshirts": (700, 1800), "Sweaters": (700, 1800),
    "Jeans": (800, 2000), "Trousers": (700, 1800), "Shorts": (350, 900),
    "Track Pants": (450, 1200), "Skirts": (450, 1300), "Leggings": (200, 600),
    "Dresses": (700, 2500), "Sarees": (900, 4000), "Kurta Sets": (900, 2500),
    "Jackets": (1200, 3500), "Blazers": (1800, 4500),
    "Casual Shoes": (1000, 3000), "Sports Shoes": (1500, 4500),
    "Formal Shoes": (1200, 3500), "Heels": (900, 2800), "Flats": (500, 1500),
    "Sandals": (400, 1500), "Flip Flops": (150, 500),
    "Handbags": (800, 3500), "Backpacks": (700, 2500), "Clutches": (500, 1800),
    "Watches": (1200, 6000), "Sunglasses": (400, 2500), "Wallets": (300, 1200),
    "Belts": (250, 900), "Socks": (80, 250), "Caps": (200, 600),
    "Earrings": (150, 900), "Pendant": (250, 1200), "Ring": (200, 1000),
}

# Default range for any article type not listed above, by item type.
ITEM_TYPE_PRICES = {
    "tops": (350, 1200), "bottoms": (500, 1500), "all-body": (700, 2500),
    "outerwear": (1200, 3500), "shoes": (800, 2500), "bags": (600, 2500),
    "accessories": (150, 900), "jewellery": (200, 1200), "hats": (200, 600),
    "scarves": (200, 700), "sunglasses": (400, 2000),
}


def demo_brand(product_id):
    #The same id always gives the same brand.
    return BRANDS[product_id % len(BRANDS)]


def demo_price(product_id, article_type, kind):
    """random.Random(product_id) is a random generator seeded with the id, so it
    always produces the same "random" number for that id.
    """
    low, high = ARTICLE_TYPE_PRICES.get(article_type) or ITEM_TYPE_PRICES[kind]
    return random.Random(product_id).randrange(low, high + 1, 10)

# --- Colours -------------------------------------------------------------------
# Every colour that appears in styles.csv. A few products have "NA" as colour
# (for example "Wrangler Men Blue Texas Jeans"), so we look for one of these
# words in the product name instead.
KNOWN_COLOURS = [
    "Beige", "Black", "Blue", "Bronze", "Brown", "Burgundy", "Charcoal",
    "Coffee Brown", "Copper", "Cream", "Fluorescent Green", "Gold", "Green",
    "Grey", "Grey Melange", "Khaki", "Lavender", "Lime Green", "Magenta",
    "Maroon", "Mauve", "Metallic", "Multi", "Mushroom Brown", "Mustard",
    "Navy Blue", "Nude", "Off White", "Olive", "Orange", "Peach", "Pink",
    "Purple", "Red", "Rose", "Rust", "Sea Green", "Silver", "Skin", "Steel",
    "Tan", "Taupe", "Teal", "Turquoise Blue", "White", "Yellow",
]


def colour_from_name(name):
    """Return the first known colour written in the name, or None.

    Longer colours are tried first, so "Navy Blue Shirt" gives "Navy Blue",
    not "Blue". Whole words only, so "Tank" does not match "Tan".
    """
    for colour in sorted(KNOWN_COLOURS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(colour)}\b", name, re.IGNORECASE):
            return colour
    return None


def clean(value):
    value = value.strip()
    return None if value in EMPTY_VALUES else value


def read_styles(folder):
    """
    Skips broken lines (a comma inside the name gives more than 10 values)
    and rows that are not Apparel, Accessories or Footwear.
    """
    folder = Path(folder)
    images_dir = folder / "images"
    # Read the photo names once (fast), instead of checking 41,000 files one by one.
    photos = set(p.name for p in images_dir.iterdir()) if images_dir.is_dir() else set()

    with open(folder / "styles.csv", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        next(reader)                              # skip the header line
        for row in reader:
            if len(row) != NUM_COLUMNS:           # broken line
                continue
            (product_id, gender, master_category, sub_category, article_type,
             colour, season, year, usage, name) = row
            if master_category not in FASHION_CATEGORIES:
                continue

            # Colour: from the colour column, else from the name. The database
            # needs a colour, so a product with neither is skipped.
            color = clean(colour) or colour_from_name(name)
            if color is None:
                continue

            pid = int(product_id)
            article = article_type.strip()
            kind = item_type(master_category.strip(), sub_category.strip(), article)
            photo = f"{product_id}.jpg"
            yield {
                "id": pid,
                "name": name.strip(),
                "brand": demo_brand(pid),
                "gender": gender.strip(),
                "item_type": kind,
                "article_type": article,
                "color": color,
                "usage": clean(usage),
                "season": clean(season),
                "price_egp": demo_price(pid, article, kind),
                "in_stock": True,
                "image_path": f"images/{photo}" if photo in photos else None,
            }


if __name__ == "__main__":
    products = list(read_styles("data/fashion_product_images"))
    print("Products:", len(products))
    print("First:", products[0])
    by_id = {p["id"]: p for p in products}
    print("5402 season:", by_id[5402]["season"])
    print("39403 image_path:", by_id[39403]["image_path"])
    print("No season:", sum(p["season"] is None for p in products),
          "| no usage:", sum(p["usage"] is None for p in products),
          "| no photo:", sum(p["image_path"] is None for p in products),
          "| no colour:", sum(p["color"] is None for p in products))
    from collections import Counter
    print("Item types:", Counter(p["item_type"] for p in products).most_common())
    print("Brands:", Counter(p["brand"] for p in products).most_common())
    for i in (39386, 15970, 59263, 6889):
        p = by_id[i]
        print(i, p["article_type"], "|", p["brand"], "|", p["price_egp"], "EGP")
