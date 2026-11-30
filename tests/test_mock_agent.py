import copy
import unittest
from unittest.mock import patch

from agent.catalog import default_catalog
from agent.cli import mock_answer_question


class MockAgentTests(unittest.TestCase):
    def assert_reply_has(self, question, product_ids, facts):
        response = mock_answer_question("mock-facts-test", question)
        self.assertEqual(response["status"], "ok")
        self.assertCountEqual(response["product_ids"], product_ids)
        answer = response["answer"].casefold()
        for fact in facts:
            with self.subTest(fact=fact):
                self.assertIn(fact.casefold(), answer)
        self.assertNotIn("giảm giá", answer)
        self.assertNotIn("khuyến mãi", answer)
        return answer

    def test_m220_information_includes_connectivity_silent_clicks_and_battery(self):
        self.assert_reply_has(
            "Chuột không dây Logitech M220 có những tính năng gì nổi bật và pin dùng được bao lâu?",
            ["SP001"],
            ["M220", "2.4GHz", "USB Receiver", "Silent", "18 tháng", "12 tháng"],
        )

    def test_ek87_information_includes_switch_options_and_rainbow_led(self):
        self.assert_reply_has(
            "Bàn phím cơ DareU EK87 dùng loại switch gì và có đèn LED không?",
            ["SP004"],
            ["EK87", "switch", "Red", "Brown", "Blue", "LED", "Rainbow", "87 phím"],
        )

    def test_monitor_light_information_includes_power_and_glare_control(self):
        self.assert_reply_has(
            "Đèn treo màn hình Baseus i-wok 3 cấp nguồn qua đâu và có bị chói mắt không?",
            ["SP015"],
            ["i-wok 3", "Type-C", "5V", "bất đối xứng", "chống phản chiếu"],
        )

    def test_orico_information_includes_aluminium_and_six_height_levels(self):
        self.assert_reply_has(
            "Giá đỡ laptop Orico LST-2A làm bằng chất liệu gì và điều chỉnh được mấy nấc?",
            ["SP011"],
            ["Orico", "nhôm", "6 mức", "15 đến 45 độ"],
        )

    def test_portable_keyboard_recommendation_explains_device_compatibility(self):
        self.assert_reply_has(
            "Shop có bàn phím nào dùng được cho cả iPad và laptop để làm văn phòng tiện di chuyển không?",
            ["SP005"],
            ["K380", "Bluetooth", "3 thiết bị", "iOS", "Windows", "macOS"],
        )

    def test_mouse_comparison_includes_connection_and_silent_click_difference(self):
        answer = self.assert_reply_has(
            "So sánh giúp mình chuột Razer DeathAdder Essential và Logitech M220 khác nhau ở những điểm nào?",
            ["SP001", "SP002"],
            ["Razer", "M220", "có dây", "không dây", "6400", "Silent"],
        )
        self.assertRegex(answer, r"450[.,]?000")
        self.assertRegex(answer, r"299[.,]?000")

    def test_keyboard_comparison_includes_hotswap_connections_and_rainbow_led(self):
        answer = self.assert_reply_has(
            "Bàn phím FL-Esports GP75 và DareU EK87 khác nhau thế nào, chiếc nào dùng cao cấp hơn?",
            ["SP004", "SP006"],
            ["GP75", "EK87", "3 chế độ", "hotswap", "tiêu âm", "Rainbow"],
        )
        self.assertRegex(answer, r"1[.,]?450[.,]?000")
        self.assertRegex(answer, r"590[.,]?000")

    def test_headphone_comparison_includes_wireless_anc_and_wired_microphone(self):
        answer = self.assert_reply_has(
            "Shop so sánh tai nghe chụp tai Havit H2002D và Sony WH-CH720N giúp tôi?",
            ["SP007", "SP009"],
            ["Havit", "Sony", "3.5mm", "mic", "tháo rời", "không dây", "chống ồn", "35 giờ"],
        )
        self.assertRegex(answer, r"490[.,]?000")
        self.assertRegex(answer, r"2[.,]?290[.,]?000")

    def test_sold_out_answers_do_not_mention_unlisted_alternatives(self):
        cases = [
            ("Delux M618 Mini còn hàng để đặt không?", "SP003", "M220", r"550[.,]?000"),
            ("Hub Ugreen 70411 còn hàng để đặt không?", "SP012", "Baseus", r"450[.,]?000"),
        ]
        for question, product_id, unlisted_name, price in cases:
            with self.subTest(product_id=product_id):
                answer = self.assert_reply_has(question, [product_id], ["hết hàng"])
                self.assertNotIn(unlisted_name.casefold(), answer)
                self.assertRegex(answer, price)
                self.assertRegex(answer, r"chưa thể đặt|chưa thể mua|không thể đặt|không thể mua")

    def test_information_uses_current_catalog_features(self):
        catalog = copy.deepcopy(default_catalog)
        catalog.get_product("SP015")["features"][-1] = "Cấp nguồn qua cổng USB Type-C 9V"
        with patch("agent.cli.default_catalog", catalog):
            answer = self.assert_reply_has(
                "Đèn Baseus i-wok 3 dùng nguồn điện gì?", ["SP015"], ["Type-C", "9V"]
            )
        self.assertNotIn("5v", answer)

    def test_no_keyboard_fits_500k_mock_comment_budget(self):
        response = mock_answer_question("mock-comment-003", "Có bàn phím nào dưới 500k bấm êm không?")
        self.assertEqual(response["status"], "no_data")
        self.assertEqual(response["product_ids"], [])
        self.assertIn("chưa có sản phẩm phù hợp", response["answer"].casefold())
        self.assertNotIn("Havit", response["answer"])

    def test_budget_recommendation_keeps_requested_product_category(self):
        response = mock_answer_question("mock-budget", "Có tai nghe nào dưới 300k không?")
        self.assertEqual(response["status"], "no_data")
        self.assertEqual(response["product_ids"], [])

    def test_budget_recommendation_excludes_sold_out_products(self):
        catalog = copy.deepcopy(default_catalog)
        catalog.get_product("SP001")["stock"] = 0
        with patch("agent.cli.default_catalog", catalog):
            response = mock_answer_question("mock-budget", "Chuột không dây dưới 300k?")
        self.assertEqual(response["status"], "no_data")
        self.assertEqual(response["product_ids"], [])

    def test_unknown_model_does_not_suggest_a_different_product(self):
        for question in ["SP999 còn hàng không?", "Chuột Logitech M999 còn hàng không?"]:
            with self.subTest(question=question):
                response = mock_answer_question("mock-unknown", question)
                self.assertEqual(response["status"], "no_data")
                self.assertEqual(response["product_ids"], [])

    def test_out_of_scope_reply_does_not_invent_promotions(self):
        response = mock_answer_question("mock-weather", "Thời tiết hôm nay có mưa không?")
        self.assertEqual(response["status"], "no_data")
        self.assertEqual(response["product_ids"], [])
        self.assertNotIn("khuyến mãi", response["answer"].casefold())


if __name__ == "__main__":
    unittest.main()
