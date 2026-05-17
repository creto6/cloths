import json
from pathlib import Path


def handler(request):
    data_path = Path(__file__).resolve().parents[1] / "data" / "top_products.json"
    if not data_path.exists():
        return {
            "statusCode": 404,
            "headers": {"content-type": "application/json"},
            "body": json.dumps({"error": "Top product data not found."}),
        }

    body = data_path.read_text(encoding="utf-8")
    return {
        "statusCode": 200,
        "headers": {"content-type": "application/json"},
        "body": body,
    }
