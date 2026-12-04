import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
catalog_path = root / "data" / "products.json"
policy_path = root / "data" / "store_policy.md"

products = json.loads(catalog_path.read_text(encoding="utf-8"))
required = {
    "id", "name", "category", "description", "price_vnd", "stock",
    "features", "suitable_for", "warranty_months", "data_type",
}
assert len(products) == 15, "Can doi chieu lai so san pham"
ids = [p["id"] for p in products]
assert len(ids) == len(set(ids)), "Trung ma san pham"
for item in products:
    assert required <= item.keys(), item.get("id")
    for key in ("price_vnd", "stock", "warranty_months"):
        assert type(item[key]) is int and item[key] >= 0, (item["id"], key)
    assert isinstance(item["features"], list) and item["features"], item["id"]
    assert item["data_type"] == "simulated", item["id"]

policy = policy_path.read_text(encoding="utf-8").strip()
assert policy, "Chinh sach dang rong"

print("DATA CHECK OK; product count:", len(products))
print("SOLD OUT:", [p["id"] for p in products if p["stock"] == 0])
for path in (catalog_path, policy_path):
    print(path.name, "SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
