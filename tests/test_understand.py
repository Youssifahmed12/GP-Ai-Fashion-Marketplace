import unittest

from master.understand import clean_request, parse_price, understand


class FakeLLM:
    """Returns a fixed answer and remembers what it was asked."""

    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def json(self, system, message, schema, temperature=0.2):
        self.calls.append((system, message, schema))
        return self.answer


def good(**changes):
    raw = {
        "language": "en",
        "query_en": "blue t-shirt",
        "wants": ["tops"],
        "occasion": None,
        "gender": None,
        "min_price": None,
        "max_price": None,
        "total_budget": None,
        "colors": [],
    }
    raw.update(changes)
    return raw


class ParsePriceTests(unittest.TestCase):
    def test_numbers_become_whole_numbers(self):
        self.assertEqual(parse_price(2000), 2000)
        self.assertIsInstance(parse_price(2000.0), int)

    def test_text_with_currency_commas_or_arabic_digits(self):
        for text in ("2000 EGP", "2,000", "٢٠٠٠", "تحت 2000 جنيه"):
            with self.subTest(text=text):
                self.assertEqual(parse_price(text), 2000)

    def test_decimals_are_kept(self):
        self.assertEqual(parse_price("1500.5"), 1500.5)

    def test_invalid_values_become_none(self):
        for value in (None, True, 0, -5, "cheap", float("nan"), float("inf"), [1]):
            with self.subTest(value=value):
                self.assertIsNone(parse_price(value))

    def test_thousand_suffixes(self):
        for text, expected in (("2k", 2000), ("1.5K", 1500), ("2 الف", 2000), ("٢ ألف", 2000)):
            with self.subTest(text=text):
                self.assertEqual(parse_price(text), expected)

    def test_thousand_word_inside_another_word_is_ignored(self):
        self.assertEqual(parse_price("500 الفستان"), 500)
        self.assertEqual(parse_price("5 kurta"), 5)


class CleanRequestTests(unittest.TestCase):
    def test_unknown_types_are_dropped(self):
        result = clean_request(good(wants=["shoes", "gym shoes", "shoes", "dress"]))
        self.assertEqual(result["wants"], ["shoes", "dress"])

    def test_empty_wants_stays_empty(self):
        self.assertEqual(clean_request(good(wants=[]))["wants"], [])

    def test_gender_is_matched_ignoring_case_and_invalid_is_none(self):
        self.assertEqual(clean_request(good(gender="men"))["gender"], "Men")
        self.assertIsNone(clean_request(good(gender="Unisex"))["gender"])
        self.assertIsNone(clean_request(good(gender="robot"))["gender"])

    def test_unknown_occasion_is_none(self):
        self.assertIsNone(clean_request(good(occasion="university"))["occasion"])
        self.assertEqual(clean_request(good(occasion="Wedding"))["occasion"], "wedding")

    def test_unknown_language_falls_back_to_english(self):
        self.assertEqual(clean_request(good(language="fr"))["language"], "en")

    def test_colors_are_lowercased_and_not_repeated(self):
        result = clean_request(good(colors=[" Blue ", "blue", "RED", "", " "]))
        self.assertEqual(result["colors"], ["blue", "red"])

    def test_missing_fields_get_safe_defaults(self):
        self.assertEqual(
            clean_request({}),
            {
                "language": "en",
                "query_en": "",
                "wants": [],
                "occasion": None,
                "gender": None,
                "min_price": None,
                "max_price": None,
                "total_budget": None,
                "colors": [],
            },
        )

    def test_wrong_types_do_not_crash(self):
        raw = {
            "wants": "tops",
            "colors": "blue",
            "query_en": 5,
            "gender": 3,
            "occasion": ["x"],
            "max_price": [1],
        }
        result = clean_request(raw)
        self.assertEqual(result["wants"], [])
        self.assertEqual(result["colors"], [])
        self.assertEqual(result["query_en"], "")
        self.assertIsNone(result["gender"])
        self.assertIsNone(result["occasion"])
        self.assertIsNone(result["max_price"])
        self.assertEqual(clean_request([]), clean_request({}))

    def test_min_price_and_total_budget_are_cleaned_like_prices(self):
        result = clean_request(good(min_price="500 EGP", total_budget="2k"))
        self.assertEqual(result["min_price"], 500)
        self.assertEqual(result["total_budget"], 2000)

    def test_swapped_min_and_max_are_put_right(self):
        result = clean_request(good(min_price=1000, max_price=500))
        self.assertEqual((result["min_price"], result["max_price"]), (500, 1000))


class UnderstandTests(unittest.TestCase):
    def test_returns_the_cleaned_answer(self):
        llm = FakeLLM(good(wants=["shoes", "gym shoes"], max_price="2000 EGP"))
        result = understand(llm, "3ayez gazma l el gym ta7t 2000")
        self.assertEqual(result["wants"], ["shoes"])
        self.assertEqual(result["max_price"], 2000)

    def test_message_is_trimmed_and_sent_with_the_system_and_schema(self):
        llm = FakeLLM(good())
        understand(llm, "  3ayez gazma  ")
        system, message, schema = llm.calls[0]
        self.assertEqual(message, "3ayez gazma")
        self.assertIn("Franco", system)
        self.assertEqual(schema["required"], ["language", "query_en", "wants"])

    def test_empty_query_falls_back_to_the_message(self):
        llm = FakeLLM(good(query_en=""))
        self.assertEqual(understand(llm, "3ayez gazma")["query_en"], "3ayez gazma")

    def test_empty_message_raises_and_never_calls_the_llm(self):
        llm = FakeLLM(good())
        with self.assertRaises(ValueError):
            understand(llm, "   ")
        self.assertEqual(llm.calls, [])


if __name__ == "__main__":
    unittest.main()