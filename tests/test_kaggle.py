"""Tests for catalog.kaggle
They read the 8-row fake styles.csv in tests/fixtures/kaggle/:
101 shirt, 102 jacket (empty season), 103 jeans (usage NA, no photo),
104 sports shoes, 105 deodorant (not fashion), 106 broken line (comma in name),
107 jeans with colour NA but "Black" in the name, 108 jeans with colour NA and
no colour in the name (skipped: the database needs a colour).
"""
import unittest
from pathlib import Path

from catalog.kaggle import (ARTICLE_TYPE_PRICES, BRANDS, ITEM_TYPE_PRICES,
                            ITEM_TYPES, colour_from_name, item_type,
                            read_styles)

FIXTURE = Path(__file__).parent / "fixtures" / "kaggle"

AGREED_FIELDS = {"id", "name", "brand", "gender", "item_type", "article_type",
                 "color", "usage", "season", "price_egp", "in_stock", "image_path"}


class ReadStylesTest(unittest.TestCase):
    def setUp(self):
        self.products = list(read_styles(FIXTURE))
        self.by_id = {p["id"]: p for p in self.products}

    def test_keeps_only_the_good_fashion_rows(self):
        # 105 is Personal Care, 106 is a broken line, 108 has no colour: skipped.
        self.assertEqual(len(self.products), 5)
        self.assertEqual(set(self.by_id), {101, 102, 103, 104, 107})

    def test_every_product_has_exactly_the_agreed_fields(self):
        for product in self.products:
            self.assertEqual(set(product), AGREED_FIELDS)

    def test_item_types(self):
        self.assertEqual(self.by_id[101]["item_type"], "tops")
        self.assertEqual(self.by_id[102]["item_type"], "outerwear")  # jacket, not top
        self.assertEqual(self.by_id[103]["item_type"], "bottoms")
        self.assertEqual(self.by_id[104]["item_type"], "shoes")

    def test_empty_values_become_none(self):
        self.assertIsNone(self.by_id[102]["season"])   # empty in the CSV
        self.assertIsNone(self.by_id[103]["usage"])    # "NA" in the CSV
        self.assertEqual(self.by_id[101]["season"], "Fall")

    def test_missing_colour_is_taken_from_the_name(self):
        self.assertEqual(self.by_id[107]["color"], "Black")   # NA in the CSV
        self.assertEqual(self.by_id[101]["color"], "Navy Blue")  # from the column
        for product in self.products:
            self.assertIsNotNone(product["color"])           # the database needs one

    def test_image_path_only_when_the_photo_exists(self):
        self.assertEqual(self.by_id[101]["image_path"], "images/101.jpg")
        self.assertIsNone(self.by_id[103]["image_path"])  # no 103.jpg

    def test_values_are_cleaned(self):
        shirt = self.by_id[101]
        self.assertEqual(shirt["name"], "Test Men Navy Blue Shirt")
        self.assertEqual(shirt["color"], "Navy Blue")
        self.assertIs(shirt["in_stock"], True)

    def test_brand_and_price_are_the_same_on_every_run(self):
        again = list(read_styles(FIXTURE))
        self.assertEqual(self.products, again)

    def test_brand_and_price_are_believable(self):
        for product in self.products:
            self.assertIn(product["brand"], BRANDS)
            low, high = (ARTICLE_TYPE_PRICES.get(product["article_type"])
                         or ITEM_TYPE_PRICES[product["item_type"]])
            self.assertTrue(low <= product["price_egp"] <= high)
            self.assertEqual(product["price_egp"] % 10, 0)


class ColourFromNameTest(unittest.TestCase):
    def test_finds_the_colour_word(self):
        self.assertEqual(colour_from_name("Wrangler Men Blue Texas Jeans"), "Blue")

    def test_longer_colour_wins(self):
        self.assertEqual(colour_from_name("Men Navy Blue Shirt"), "Navy Blue")
        self.assertEqual(colour_from_name("Women Off White Kurta"), "Off White")

    def test_whole_words_only(self):
        self.assertIsNone(colour_from_name("Men Tank Top"))   # "Tan" is not a colour here

    def test_no_colour(self):
        self.assertIsNone(colour_from_name("Men Texas Jeans"))


class ItemTypeTest(unittest.TestCase):
    def test_article_type_wins_over_sub_category(self):
        self.assertEqual(item_type("Apparel", "Topwear", "Blazers"), "outerwear")
        self.assertEqual(item_type("Apparel", "Innerwear", "Briefs"), "bottoms")

    def test_sub_category(self):
        self.assertEqual(item_type("Accessories", "Eyewear", "Sunglasses"), "sunglasses")
        self.assertEqual(item_type("Apparel", "Saree", "Sarees"), "all-body")

    def test_falls_back_on_master_category(self):
        self.assertEqual(item_type("Accessories", "Watches", "Watches"), "accessories")
        self.assertEqual(item_type("Footwear", "Something New", "Boots"), "shoes")

    def test_always_one_of_the_eleven_types(self):
        self.assertEqual(len(ITEM_TYPES), 11)
        for args in [("Apparel", "Topwear", "Tshirts"), ("Accessories", "Bags", "Handbags"),
                     ("Accessories", "Headwear", "Caps"), ("Accessories", "Jewellery", "Ring"),
                     ("Accessories", "Stoles", "Stoles")]:
            self.assertIn(item_type(*args), ITEM_TYPES)


if __name__ == "__main__":
    unittest.main()
