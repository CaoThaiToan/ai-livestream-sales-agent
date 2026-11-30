import unittest

from agent.catalog import default_catalog
from agent.query import select_products


class ProductSpecificationLookupTests(unittest.TestCase):
    def test_named_products_keep_context_when_asked_about_specifications(self):
        cases = (
            ("Đèn Baseus i-wok 3 dùng nguồn 5V không?", ["SP015"]),
            ("Đèn Baseus i-wok 3 có chỉ số Ra95 không?", ["SP015"]),
            ("Sony WH-CH720N có chip V1 không?", ["SP009"]),
            ("Chuột Logitech M220 kết nối 2.4GHz không?", ["SP001"]),
        )
        for question, expected_ids in cases:
            with self.subTest(question=question):
                products, _ = select_products(default_catalog, question)
                self.assertEqual([product["id"] for product in products], expected_ids)

    def test_category_question_keeps_products_with_known_specification(self):
        products, _ = select_products(default_catalog, "Đèn có chỉ số Ra95 không?")
        self.assertEqual([product["id"] for product in products], ["SP015"])

    def test_unknown_models_remain_rejected_when_specifications_are_present(self):
        for question in (
            "Chuột Logitech M999 có chỉ số Ra95 không?",
            "So sánh M220 và M999 có kết nối 2.4GHz không?",
        ):
            with self.subTest(question=question):
                products, instruction = select_products(default_catalog, question)
                self.assertEqual(products, [])
                self.assertIn("m999", instruction)


if __name__ == "__main__":
    unittest.main()
