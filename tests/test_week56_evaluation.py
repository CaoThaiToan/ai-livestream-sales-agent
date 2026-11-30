import csv
import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('week56_benchmark', Path(__file__).with_name('run_tests.py'))
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with benchmark.DEFAULT_QUESTIONS_FILE.open(encoding='utf-8-sig') as f:
            cls.rows = {row['id']: row for row in csv.DictReader(f)}

    def test_prices_support_grouped_digits_and_spoken_units(self):
        for text in ['1.450.000', '1,450,000', '1450000', '1450k', '1,45 triệu', '1450 nghìn']:
            with self.subTest(text=text):
                self.assertEqual(benchmark.normalize_text(text), '1450000')
        self.assertFalse(benchmark.fact_matches('450.000', '1450000'))

    def test_price_with_attached_currency_suffix_is_accepted(self):
        response = {'status':'ok','product_ids':['SP002'],
                    'answer':'Razer DeathAdder Essential giá 450.000đ, còn hàng.'}
        self.assertTrue(benchmark.evaluate_response(self.rows['Q05'], response)[0])

    def test_negated_in_stock_claim_does_not_pass(self):
        for text in ['không còn hàng', 'chưa có sẵn hàng', 'chẳng còn hàng']:
            with self.subTest(text=text):
                response = {'status':'ok', 'product_ids':['SP002'],
                            'answer':'Razer DeathAdder Essential giá 450.000 đồng, '+text+'.'}
                self.assertFalse(benchmark.evaluate_response(self.rows['Q05'], response)[0])

    def test_correct_out_of_stock_refusal_is_allowed(self):
        response = {'status': 'ok', 'product_ids': ['SP003'],
                    'answer': 'Delux M618 Mini giá 550 nghìn, hiện hết hàng, không nhận đơn.'}
        self.assertTrue(benchmark.evaluate_response(self.rows['Q06'], response)[0])
        response['answer'] = 'Delux M618 Mini giá 550 nghìn, hiện hết hàng nhưng vẫn nhận đơn.'
        self.assertFalse(benchmark.evaluate_response(self.rows['Q06'], response)[0])

    def test_valid_id_does_not_hide_an_extra_wrong_id(self):
        response = {'status': 'ok', 'product_ids': ['SP002', 'SP999'],
                    'answer': 'Razer DeathAdder Essential giá 450.000 đồng, còn hàng.'}
        self.assertFalse(benchmark.evaluate_response(self.rows['Q05'], response)[0])

    def test_schema_errors_and_empty_criteria_do_not_pass(self):
        for response in [None, {}, {'status':'ok', 'answer':'', 'product_ids':[]},
                         {'status':'ok', 'answer':'hello', 'product_ids':'SP001'}]:
            with self.subTest(response=response):
                self.assertFalse(benchmark.evaluate_response({}, response)[0])

    def test_mandatory_question_facts_cannot_be_omitted(self):
        incomplete = {
            'Q01': ('SP001', 'Logitech M220 giá 299.000 đồng, bảo hành 12 tháng.'),
            'Q02': ('SP004', 'DareU EK87 giá 590.000 đồng, còn hàng.'),
            'Q03': ('SP015', 'Baseus i-wok 3 giá 490.000 đồng, còn hàng.'),
            'Q04': ('SP011', 'Orico LST-2A giá 180.000 đồng, còn hàng.'),
        }
        for qid, (pid, answer) in incomplete.items():
            with self.subTest(qid=qid):
                self.assertFalse(benchmark.evaluate_response(self.rows[qid],
                    {'status':'ok', 'product_ids':[pid], 'answer':answer})[0])

    def test_benchmark_writes_failures_and_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            questions = Path(tmp) / 'questions.csv'
            result = Path(tmp) / 'result.csv'
            row = self.rows['Q05']
            with questions.open('w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=row.keys())
                writer.writeheader()
                writer.writerow(row)
            with patch.object(benchmark, 'mock_answer_question', return_value={
                'status':'ok', 'product_ids':['SP002'], 'answer':'Giá sai, thiếu thông tin.'
            }), redirect_stdout(io.StringIO()):
                code = benchmark.run_benchmark(True, questions, result)
            self.assertEqual(code, 1)
            with result.open(encoding='utf-8-sig') as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[0]['mode'], 'mock')
            self.assertEqual(rows[0]['passed'], 'FAILED')


if __name__ == '__main__':
    unittest.main()
