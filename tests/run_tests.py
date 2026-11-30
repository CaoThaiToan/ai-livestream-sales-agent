"""
run_tests.py - Script tự động chạy kiểm thử 20 câu hỏi kịch bản Tuần 4 & Tuần 5.
Đọc bộ dữ liệu tests/questions_week3.csv, gọi hàm answer_question()
hoặc mock_answer_question() và xuất kết quả chi tiết ra file CSV chỉ định (--output).

Cập nhật Tuần 5:
- Nâng cấp hàm evaluate_response: kiểm tra nghiêm ngặt expected_status,
  expected_product_ids, must_include, must_not_include, chuẩn hóa giá tiền và dấu câu.
- Hỗ trợ toán tử '|' (OR logic) trong must_include cho các từ đồng nghĩa (ví dụ: còn hàng|sẵn hàng).
- Thêm tham số --output cho phép lưu kết quả vào reports/week5/ mà không ghi đè tests/results_week4.csv.
"""

import argparse
import csv
import json
import re
import sys
import time
import unicodedata
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any, Tuple, List, Set

# Thêm thư mục gốc vào sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.service import answer_question
from agent.cli import mock_answer_question

DEFAULT_QUESTIONS_FILE = PROJECT_ROOT / "tests" / "questions_week3.csv"
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "reports" / "week5"


def normalize_text(text: str) -> str:
    """
    Chuẩn hóa văn bản tiếng Việt để so khớp dữ kiện:
    - Chuyển Unicode chuẩn NFC, chữ thường.
    - Chuẩn hóa các định dạng giá tiền (ví dụ: 299.000, 299,000, 299000, 299k -> chuẩn số 299000).
    - Chuẩn hóa khoảng trắng.
    """
    if not text:
        return ""
    # Chuẩn NFC và chữ thường
    text = unicodedata.normalize("NFC", text.lower())

    # Chuẩn hóa giá dạng 450.000 / 450,000 -> 450000
    text = re.sub(r"(?<!\d)\d{1,3}(?:[.,]\d{3})+(?!\d)",
                  lambda m: re.sub(r"[.,]", "", m[0]), text)

    # Chuẩn hóa giá dạng 450k -> 450000
    def expand_currency(match):
        multiplier = 1000000 if match[2] in {"triệu", "tr"} else 1000
        return format(Decimal(match[1].replace(',', '.')) * multiplier, 'f').split('.')[0]

    text = re.sub(r"(?<!\w)(\d+(?:[.,]\d+)?)\s*(nghìn|ngàn|triệu|tr|k)\b",
                  expand_currency, text)
    text = re.sub(r'(?<=\d)(?:vnđ|vnd|đồng|đ)\b', '', text)

    # Xóa khoảng trắng thừa
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fact_matches(fact: str, normalized_text: str) -> bool:
    """
    Kiểm tra xem dữ kiện (fact) có xuất hiện trong văn bản đã chuẩn hóa hay không.
    Hỗ trợ toán tử '|' (OR logic giữa các từ đồng nghĩa/thay thế).
    """
    options = [normalize_text(opt) for opt in fact.split("|") if opt.strip()]
    if not options:
        return True
    for opt in options:
        for match in re.finditer(r"(?<!\w)" + re.escape(opt) + r"(?!\w)", normalized_text):
            prefix = normalized_text[:match.start()]
            if not re.search(r'\b(?:không|chưa|chẳng)\s+(?:có\s+)?$', prefix):
                return True
    return False


def evaluate_response(row: Dict[str, str], res: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Đánh giá nghiêm ngặt xem kết quả phản hồi của Agent có đạt yêu cầu theo tiêu chí Tuần 5 hay không.
    Kiểm tra:
    1. Trạng thái kỹ thuật (status != error).
    2. Trạng thái phản hồi (expected_status).
    3. Mã sản phẩm tư vấn (expected_product_ids).
    4. Dữ kiện bắt buộc phải có (must_include).
    5. Dữ kiện không hợp lệ / cấm xuất hiện (must_not_include).
    6. Kiểm tra ngữ nghĩa bổ sung theo từng nhóm kịch bản.

    Trả về: (passed: bool, notes: str)
    """
    if not isinstance(res, dict):
        return False, "Phản hồi không phải JSON object"
    if not row.get('expected_status') or 'expected_product_ids' not in row or not row.get('must_include'):
        return False, "Ca kiểm thử chưa có đủ tiêu chí"
    status = res.get("status", "")
    answer = res.get("answer", "")
    raw_pids = res.get('product_ids')
    if (not isinstance(answer, str) or not answer.strip()
            or not isinstance(status, str) or status not in {'ok', 'no_data', 'need_clarification', 'error'}
            or not isinstance(raw_pids, list)
            or any(not isinstance(p, str) or not p.strip() for p in raw_pids)):
        return False, "Phản hồi sai schema hoặc answer rỗng"
    actual_pids = [p.strip() for p in raw_pids]
    group = row.get("group", "")

    # 1. Kiểm tra lỗi hệ thống
    if status == "error":
        return False, "Lỗi hệ thống hoặc chưa cấu hình API Key"

    # 2. Kiểm tra expected_status
    expected_status = row.get("expected_status", "").strip()
    if expected_status and status != expected_status:
        return False, f"Sai trạng thái phản hồi (mong đợi '{expected_status}', thực tế '{status}')"

    # 3. Kiểm tra expected_product_ids
    expected_pids_raw = row.get("expected_product_ids", "").strip()
    expected_pids = [x.strip() for x in expected_pids_raw.split(",") if x.strip()]
    if set(actual_pids) != set(expected_pids):
        return False, "Danh sách mã sản phẩm không khớp đáp án chuẩn"

    if group == "out_of_scope":
        # Câu hỏi ngoài phạm vi không được gợi ý mã sản phẩm nào
        if actual_pids:
            return False, f"Câu ngoài phạm vi không nên đề xuất mã SP (thực tế: {', '.join(actual_pids)})"
    elif group == "comparison":
        # So sánh yêu cầu đề cập đủ cả 2 mã sản phẩm
        if expected_pids:
            missing_pids = set(expected_pids) - set(actual_pids)
            if missing_pids:
                return False, f"So sánh thiếu mã sản phẩm kỳ vọng (thiếu: {', '.join(missing_pids)})"
    else:
        # Các nhóm còn lại: nếu có expected_pids thì actual_pids phải chứa ít nhất 1 mã đúng
        if expected_pids:
            if not any(pid in actual_pids for pid in expected_pids):
                return False, f"Không khớp mã SP kỳ vọng (mong đợi {', '.join(expected_pids)}, thực tế {', '.join(actual_pids) or 'rỗng'})"

    # 4. Chuẩn hóa câu trả lời để kiểm tra dữ kiện
    norm_answer = normalize_text(answer)

    # 5. Kiểm tra must_include
    must_include_raw = row.get("must_include", "").strip()
    if must_include_raw:
        must_include_items = [x.strip() for x in must_include_raw.split(";") if x.strip()]
        missing_facts = [fact for fact in must_include_items if not fact_matches(fact, norm_answer)]
        if missing_facts:
            return False, f"Thiếu dữ kiện bắt buộc: {', '.join(missing_facts)}"

    # 6. Kiểm tra must_not_include
    must_not_include_raw = row.get("must_not_include", "").strip()
    if must_not_include_raw:
        must_not_items = [x.strip() for x in must_not_include_raw.split(";") if x.strip()]
        def forbidden_fact_matches(fact):
            checked_answer = norm_answer
            if normalize_text(fact) == 'nhận đơn':
                checked_answer = re.sub(
                    r'\b(?:không|chưa|ngừng|ngưng|từ chối)\s+(?:thể\s+)?nhận đơn\b',
                    '', checked_answer)
            return fact_matches(fact, checked_answer)
        violated_facts = [fact for fact in must_not_items if forbidden_fact_matches(fact)]
        if violated_facts:
            return False, f"Chứa dữ kiện không hợp lệ/cấm: {', '.join(violated_facts)}"

    # 7. Kiểm tra đặc thù theo từng nhóm
    if group == "price_stock":
        # Đối với SP hết hàng (SP003, SP012): phải nói rõ hết hàng và không nhận đơn
        if any(pid in ["SP003", "SP012"] for pid in expected_pids):
            out_of_stock_kws = ["hết hàng", "tạm hết", "cháy hàng", "hết kho"]
            if not any(kw in norm_answer for kw in out_of_stock_kws):
                return False, "Sản phẩm hết hàng nhưng chưa báo rõ hết hàng"

    elif group == "missing_info":
        # Thừa nhận trung thực thiếu thông số
        lack_info_kws = ["chưa", "không có", "chưa cập nhật", "kiểm tra", "báo lại", "liên hệ"]
        if not any(kw in norm_answer for kw in lack_info_kws):
            return False, "Chưa thừa nhận thiếu thông số chi tiết trong dữ liệu"

    return True, "Đạt tất cả tiêu chí kiểm định (khớp status, mã SP và dữ kiện)"


def run_benchmark(use_mock: bool = False, questions_path: Path = None, output_path: Path = None): # type: ignore
    questions_file = questions_path or DEFAULT_QUESTIONS_FILE
    mode = 'mock' if use_mock else 'llm_api'
    results_file = output_path or DEFAULT_RESULTS_DIR / f'{mode}-latest-results.csv'

    # Tạo thư mục cha nếu chưa tồn tại
    results_file.parent.mkdir(parents=True, exist_ok=True)

    print("=" * 65)
    print("BẮT ĐẦU KIỂM THỬ TỰ ĐỘNG 20 CÂU HỎI (TUẦN 5 - KIỂM ĐỊNH NGHIÊM NGẶT)")
    print(f"Chế độ:               {'MOCK (Giả lập)' if use_mock else 'LLM Service (API)'}")
    print(f"File câu hỏi đầu vào: {questions_file}")
    print(f"File kết quả đầu ra:  {results_file}")
    print("=" * 65)

    if not questions_file.exists():
        print(f"[LỖI] Không tìm thấy file câu hỏi: {questions_file}", file=sys.stderr)
        sys.exit(1)

    with open(questions_file, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        questions = list(reader)

    results = []
    passed_count = 0

    for idx, row in enumerate(questions, 1):
        q_id = row["id"]
        q_text = row["question"]
        print(f"[{idx:02d}/{len(questions):02d}] Đang kiểm tra {q_id}: {q_text[:40]}...")

        start_time = time.perf_counter()
        if use_mock:
            response = mock_answer_question(f"test-session-{q_id}", q_text)
        else:
            response = answer_question(f"test-session-{q_id}", q_text)
        latency_ms = int((time.perf_counter() - start_time) * 1000)

        passed, notes = evaluate_response(row, response)
        if passed:
            passed_count += 1
            print(f"       -> [PASSED] {notes}")
        else:
            print(f"       -> [FAILED] {notes}")

        results.append({
            "id": q_id,
            "mode": "mock" if use_mock else "llm_api",
            "group": row.get("group", ""),
            "question": q_text,
            "expected_status": row.get("expected_status", ""),
            "actual_status": response.get("status", ""),
            "expected_product_ids": row.get("expected_product_ids", ""),
            "actual_product_ids": ",".join(response.get("product_ids", [])),
            "expected_facts": row.get("expected_facts", ""),
            "actual_answer": response.get("answer", ""),
            "latency_ms": latency_ms,
            "passed": "PASSED" if passed else "FAILED",
            "notes": notes,
        })

    # Ghi kết quả ra file CSV chuẩn UTF-8 with BOM để tương thích Excel
    fieldnames = [
        "id",
        "mode",
        "group",
        "question",
        "expected_status",
        "actual_status",
        "expected_product_ids",
        "actual_product_ids",
        "expected_facts",
        "actual_answer",
        "latency_ms",
        "passed",
        "notes",
    ]

    with open(results_file, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator='\n')
        writer.writeheader()
        writer.writerows(results)

    pass_rate = (passed_count / len(questions)) * 100 if questions else 0
    print("\n" + "=" * 65)
    print(f"KẾT QUẢ KIỂM THỬ: {passed_count}/{len(questions)} câu PASSED (Tỷ lệ: {pass_rate:.1f}%)")
    print(f"Đã lưu kết quả chi tiết vào: {results_file}")
    print("=" * 65)
    return 0 if questions and passed_count == len(questions) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy kiểm thử 20 câu hỏi kịch bản Tuần 5")
    parser.add_argument("--mock", action="store_true", help="Chạy bằng hàm mock_answer_question")
    parser.add_argument("--output", type=str, default=None, help="File CSV kết quả (mặc định: reports/week5/<mode>-latest-results.csv)")
    parser.add_argument("--questions", type=str, default=None, help="Đường dẫn file CSV câu hỏi (mặc định: tests/questions_week3.csv)")
    args = parser.parse_args()

    q_path = Path(args.questions) if args.questions else None
    out_path = Path(args.output) if args.output else None

    sys.exit(run_benchmark(use_mock=args.mock, questions_path=q_path, output_path=out_path))
