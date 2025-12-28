import argparse
import json
import sys
import urllib.request
from urllib.error import HTTPError, URLError


REQUIRED_SNIPPETS = [
    "<select id=\"customerSelect\">",
    "id=\"messages\"",
    "id=\"quickActions\"",
    "id=\"servicesList\"",
]

QUICK_ACTION_LABELS = [
    "Balance",
    "Recent 10",
    "Dispute last",
    "Freeze card",
    "Loan EMI",
    "Wrong EMI",
    "Branch/ATM",
    "Request status",
    "Update contact",
    "Services",
]


def fetch_text(base_url: str, path: str) -> str:
    url = base_url.rstrip("/") + path
    try:
        with urllib.request.urlopen(url, timeout=3) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        raise RuntimeError(f"HTTP error {exc.code} for {url}") from exc
    except URLError as exc:
        raise RuntimeError(f"Cannot reach {url}. Is the server running?") from exc


def fetch_json(base_url: str, path: str):
    data = fetch_text(base_url, path)
    return json.loads(data)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    parser = argparse.ArgumentParser(description="UI smoke tests for Banking Assist")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    try:
        html = fetch_text(args.base_url, "/")
    except RuntimeError as exc:
        print(str(exc))
        return 2

    for snippet in REQUIRED_SNIPPETS:
        require(snippet in html, f"Missing UI element: {snippet}")

    for label in QUICK_ACTION_LABELS:
        require(label in html, f"Missing quick action label: {label}")

    customers = fetch_json(args.base_url, "/api/customers")
    require(isinstance(customers, list), "Customers response is not a list.")
    require(len(customers) >= 1, "No customers found. Run: python seed.py --force")
    require("id" in customers[0] and "full_name" in customers[0], "Customer shape invalid.")

    services = fetch_json(args.base_url, "/api/services")
    require(isinstance(services, list), "Services response is not a list.")
    service_names = [service.get("name", "").lower() for service in services]
    require(
        "loan closure dispute" in service_names,
        "Service 'Loan closure dispute' not found. Re-seed the DB.",
    )

    locations = fetch_json(args.base_url, "/api/locations")
    require(isinstance(locations, list), "Locations response is not a list.")
    require(len(locations) >= 1, "No locations found. Re-seed the DB.")
    require("type" in locations[0] and "address" in locations[0], "Location shape invalid.")

    print("UI smoke tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
