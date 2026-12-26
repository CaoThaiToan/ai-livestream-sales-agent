"""Routing decisions for TikTok, without a model, clock or running server."""

import importlib.util
from pathlib import Path
import unittest
import unicodedata
from unittest.mock import patch

from collectors import sales_policy
from collectors.sales_policy import Decision, classify


class SalesPolicyTests(unittest.TestCase):
    def test_price_questions_share_one_product_even_with_chat_spelling(self):
        for question in (
            'M220 giá bao nhiêu?', 'Giá SP001?', 'Cho mình xin giá Logitech M220 ạ!',
            'M220 có giá bao nhiêu?', 'M220 giá nhiêu vậy shop?', 'M220 bao nhiêu?', 'Chuột M220 giá?',
            '  m220 gia bn ạ 🙂  ', unicodedata.normalize('NFD', 'M220 bao nhiêu tiền?'),
        ):
            with self.subTest(question=question):
                self.assertEqual(classify(question), Decision(1, ('SP001', 'price')))

    def test_stock_and_prices_stay_distinct_and_catalog_punctuation_matters(self):
        for question, product, intent in (
            ('M220 còn hàng không?', 'SP001', 'stock'), ('sp001 con ko', 'SP001', 'stock'),
            ('Shop có M220 không?', 'SP001', 'stock'), ('Còn hàng M220?', 'SP001', 'stock'),
            ('Delux M618 Mini còn hàng không?', 'SP003', 'stock'),
            ('Bowie M2+ giá bao nhiêu?', 'SP008', 'price'), ('WH-CH720N giá bn?', 'SP009', 'price'),
            ('Ugreen 70411 còn hàng ko shop?', 'SP012', 'stock'), ('i-wok 3 giá?', 'SP015', 'price'),
            ('Hub Ugreen 70411 còn hàng không?', 'SP012', 'stock'),
        ):
            with self.subTest(question=question):
                self.assertEqual(classify(question), Decision(1, (product, intent)))

    def test_variants_unknown_ids_comparisons_quantities_and_mixed_intents_stay_separate(self):
        for question in (
            'M220 giá và bảo hành bao lâu?', 'M220 còn bao nhiêu chiếc?', 'M220 hồng còn không?',
            'SP001 còn 2 cái không?', 'M220 còn mấy cái?', 'M220 còn bao nhiêu?',
            'M220 giá bao nhiêu nếu lấy 5 cái?', 'M220 giá bao nhiêu còn hàng ko?',
            'M220 giá chưa tính phí ship?', 'M220 và K380 giá bao nhiêu?', 'Giá M220 SP999?',
            'Giá Logitech?', 'Giá Baseus?', 'Giá SP999?', 'M220+ giá?', 'M220-MAX giá?',
            'M220S còn hàng?', 'Bowie M2 giá?', 'So sánh M220 và K380 giá?',
            'Giá bàn phím M220?', 'SP001 không còn hàng?', 'M220 giá dưới 299k?',
            'M220 có dưới 200 nghìn không?', 'Giá bao nhiêu?', 'Còn hàng không?',
        ):
            with self.subTest(question=question):
                self.assertEqual(classify(question), Decision(1))

    def test_without_catalog_still_accept_questions_and_disable_grouping(self):
        # Isolate the unavailable catalog from the application's shared index.
        spec = importlib.util.spec_from_file_location('standalone_policy', sales_policy.__file__)
        policy = importlib.util.module_from_spec(spec)
        with patch.object(Path, 'open', side_effect=FileNotFoundError):
            spec.loader.exec_module(policy)
            self.assertEqual(policy.classify('M220 giá?'), policy.Decision(1))
            self.assertEqual(policy.classify('Chốt M220'), policy.Decision(2))

    def test_negative_intent_is_not_an_order(self):
        for question in ('Mình chưa muốn mua M220', 'Không muốn đặt hàng', 'chua mua', 'không cần mua'):
            self.assertNotEqual(classify(question).priority, 2)
        self.assertEqual(classify('Chưa muốn mua M220, chốt EK87').priority, 2)

    def test_order_interest_has_highest_priority_and_is_never_grouped(self):
        for question in ('Chốt M220', 'Mình muốn mua SP001', 'Dat hang nhu nao?',
                         'Đặt 2 cái M220 giá bao nhiêu?', 'Cho em lấy 1 con K380',
                         'Đặt M220', 'Tôi đặt chuột M220', 'Đặt giúp mình SP001'):
            with self.subTest(question=question):
                self.assertEqual(classify(question), Decision(2))

    def test_keep_browsing_greetings_unknown_products_and_policy_questions(self):
        for question in ('Chào shop 👋', 'Tư vấn chuột chơi game', 'M220 có bao nhiêu DPI?',
                         'SP001', 'Shop có iPhone 15 không?', 'Bảo hành bao lâu?',
                         'Có được đổi hàng lỗi không?', 'Giá đỡ laptop loại nào tốt?',
                         'Đánh giá SP001', '70411', 'Cài đặt M220 thế nào?', 'Lên em mã máy sưởi',
                         'Mùa này M220 có giảm không?', 'Mình đã mua SP001 rồi', 'Không mua nữa',
                         'Thời tiết mưa có ship không?', 'M220 còn bảo hành không?'):
            with self.subTest(question=question):
                self.assertEqual(classify(question), Decision(0))

    def test_skip_clear_spam_and_unrelated_chatter_only(self):
        for question in ('😍🔥🔥', '❤️', '!!!', 'aaaaaaaaa', 'Tăng follow giá rẻ inbox',
                         'https://example.org/bot', 'Vào link https://example.org để nhận quà'):
            with self.subTest(question=question):
                self.assertEqual(classify(question), Decision(0, skip_reason='spam'))
        for question in ('Thời tiết hôm nay thế nào?', 'Tỷ số bóng đá hôm nay?',
                         'Hát một bài đi', 'Kết quả xổ số hôm nay?'):
            with self.subTest(question=question):
                self.assertEqual(classify(question), Decision(0, skip_reason='off_topic'))
        for question in ('M220 chơi game bóng đá được không?', 'Hôm nay M220 giá bao nhiêu?',
                         'Shop có link mua hàng không?', 'Gửi link sản phẩm https://example.org/M220'):
            with self.subTest(question=question):
                self.assertIsNone(classify(question).skip_reason)
