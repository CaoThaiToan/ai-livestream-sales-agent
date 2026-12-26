"""
cli.py - Giao diện dòng lệnh (CLI) tương tác với AI Livestream Sales Agent.
Hỗ trợ chế độ giả lập (--mock) không tiêu tốn API key để kiểm thử tích hợp Avatar/TTS.
"""

import argparse
import io
import json
import sys
from pathlib import Path
from typing import Dict, Any

# Đảm bảo thư mục gốc dự án luôn có trong sys.path để hỗ trợ cả:
# 1) python agent/cli.py ...
# 2) python -m agent.cli ...
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Cấu hình encoding UTF-8 cho console Windows tránh lỗi hiển thị tiếng Việt
for stream in (sys.stdout, sys.stderr):
    if isinstance(stream, io.TextIOWrapper):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

try:
    from agent.catalog import default_catalog
except ImportError:
    from catalog import default_catalog

from agent.query import select_products


def _catalog_details(product: Dict[str, Any]) -> str:
    """Giữ các dữ kiện trong catalog để mock không bỏ sót thông số được hỏi."""
    description = product["description"].rstrip(".!?")
    return "; ".join([description, *product["features"]])


def mock_answer_question(session_id: str, question: str) -> Dict[str, Any]:
    """
    Tạo phản hồi giả lập (Mock) chất lượng cao dựa trên dữ liệu thật của cửa hàng.
    Giúp Toản và nhóm kiểm thử luồng TTS/Avatar độc lập mà không cần LLM API key.
    """
    if not question or not question.strip():
        return {
            "answer": "Dạ em chào bạn ạ! Bạn đang quan tâm đến sản phẩm phụ kiện nào của shop bên em thế ạ?",
            "product_ids": [],
            "status": "need_clarification"
        }

    q_lower = question.strip().lower()

    # Kịch bản 1: Ngoài phạm vi kinh doanh (điện thoại, laptop, thời tiết)
    if any(kw in q_lower for kw in ["iphone", "điện thoại", "laptop dell", "laptop macbook", "mua xe", "quần áo"]):
        return {
            "answer": "Dạ shop em chuyên về phụ kiện máy tính và thiết bị góc làm việc nên hiện chưa kinh doanh mặt hàng này bạn nhé!",
            "product_ids": [],
            "status": "no_data"
        }
    if any(kw in q_lower for kw in ["thời tiết", "mưa", "nắng", "nhiệt độ", "chính trị"]):
        return {
            "answer": "Dạ em là trợ lý bán phụ kiện công nghệ của shop ạ, em có thể tư vấn các mẫu chuột, phím hoặc tai nghe trong danh mục của shop nhé!",
            "product_ids": [],
            "status": "no_data"
        }

    # Dùng cùng bộ lọc với service để ngân sách không chọn nhầm loại hàng.
    selected_products, _ = select_products(default_catalog, question)
    if not selected_products:
        return {
            "answer": "Dạ hiện chưa có sản phẩm phù hợp với tên mẫu hoặc điều kiện bạn hỏi trong dữ liệu của shop; bạn kiểm tra lại mã hoặc điều chỉnh nhu cầu giúp em nhé!",
            "product_ids": [],
            "status": "no_data"
        }
    selected_ids = {product["id"] for product in selected_products}
    matched_products = [
        product for product in default_catalog.search_products(
            question, limit=len(default_catalog.get_all_products())
        )
        if product["id"] in selected_ids
    ]

    # Kịch bản 2: Thiếu dữ liệu thông số (màu sắc, gram, kháng nước IPX)
    if any(kw in q_lower for kw in ["màu gì", "màu hồng", "màu đỏ", "màu sắc", "bao nhiêu gram", "nặng bao nhiêu", "ipx", "chống nước"]):
        return {
            "answer": "Dạ hiện tại hệ thống dữ liệu của em chưa cập nhật thông số chi tiết này, em xin phép ghi nhận để nhân viên kiểm tra kho và phản hồi lại bạn sau nha!",
            "product_ids": [matched_products[0]["id"]] if matched_products else [],
            "status": "no_data"
        }

    # Kịch bản 3: So sánh giữa 2 sản phẩm
    if "so sánh" in q_lower or ("và" in q_lower and any(kw in q_lower for kw in ["khác nhau", "chiếc nào", "hơn"])):
        if len(matched_products) >= 2:
            p1, p2 = matched_products[:2]
            return {
                "answer": (
                    f"Dạ mẫu {p1['name']} giá {p1['price_vnd']:,} VNĐ: {_catalog_details(p1)}. "
                    f"Còn mẫu {p2['name']} giá {p2['price_vnd']:,} VNĐ: {_catalog_details(p2)}."
                ),
                "product_ids": [p1["id"], p2["id"]],
                "status": "ok"
            }

    # Kịch bản chung: Tìm kiếm sản phẩm phù hợp nhất trong Catalog
    if matched_products:
        p = matched_products[0]
        stock_text = "sẵn hàng giao ngay" if p["stock"] > 0 else "tạm hết hàng, bạn chưa thể đặt mua mẫu này"
        return {
            "answer": (
                f"Dạ mẫu {p['name']} giá {p['price_vnd']:,} VNĐ, hiện {stock_text}, "
                f"bảo hành {p['warranty_months']} tháng. {_catalog_details(p)}."
            ),
            "product_ids": [p["id"]],
            "status": "ok"
        }

    # Không xác định được nhu cầu
    return {
        "answer": "Dạ bạn có thể chia sẻ thêm cho em về mức ngân sách dự kiến hoặc nhu cầu sử dụng cụ thể để em tư vấn mẫu phù hợp nhất không ạ?",
        "product_ids": [],
        "status": "need_clarification"
    }


def main():
    parser = argparse.ArgumentParser(description="CLI tương tác với AI Livestream Sales Agent")
    # Cho phép nhận câu hỏi theo cả dạng positional (không cờ) hoặc cờ --question / -q
    parser.add_argument("pos_question", nargs="*", type=str, help="Câu hỏi từ khách hàng (positional)")
    parser.add_argument("-q", "--question", type=str, default=None, help="Câu hỏi từ khách hàng (flag)")
    parser.add_argument("--mock", action="store_true", help="Chạy chế độ giả lập (Mock) không gọi API")
    parser.add_argument("--session-id", type=str, default="cli-session-01", help="Mã phiên hội thoại")

    args = parser.parse_args()

    # Tổng hợp nội dung câu hỏi từ positional hoặc flag
    query = None
    if args.question:
        query = args.question.strip()
    elif args.pos_question:
        query = " ".join(args.pos_question).strip()

    def process_query(user_q: str):
        if args.mock:
            response = mock_answer_question(args.session_id, user_q)
        else:
            try:
                from agent.service import answer_question
                response = answer_question(args.session_id, user_q)
            except ImportError:
                print("[THÔNG BÁO] Chưa cấu hình mô-đun LLM service. Đang chuyển sang chế độ Mock:", file=sys.stderr)
                response = mock_answer_question(args.session_id, user_q)
            except Exception as e:
                response = {
                    "answer": "Dạ, em chưa kiểm tra được thông tin này. Bạn thử lại giúp em nhé.",
                    "product_ids": [],
                    "status": "error"
                }

        print(json.dumps(response, ensure_ascii=False, indent=2))

    if query:
        process_query(query)
    else:
        # Chế độ tương tác liên tục (Interactive REPL)
        print("=== AI LIVESTREAM SALES AGENT CLI ===")
        print(f"Chế độ: {'MOCK (Giả lập)' if args.mock else 'LLM Service (API)'}")
        print("Nhập câu hỏi của bạn (gõ 'exit' hoặc 'quit' để thoát):\n")

        while True:
            try:
                user_q = input("Khách xem livestream hỏi > ").strip()
                if not user_q:
                    continue
                if user_q.lower() in ["exit", "quit", "q"]:
                    print("Tạm biệt!")
                    break
                process_query(user_q)
                print()
            except (KeyboardInterrupt, EOFError):
                print("\nKết thúc phiên CLI.")
                break


if __name__ == "__main__":
    main()
