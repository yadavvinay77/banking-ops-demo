import os
import sqlite3
import random
import uuid
from datetime import datetime, timedelta

FIRST_NAMES = [
    "Ava", "Liam", "Noah", "Mia", "Ethan", "Zoe", "Owen", "Ivy", "Leo", "Nina",
    "Aria", "Mason", "Ella", "Jack", "Sofia", "Lucas", "Maya", "Henry", "Lily", "Jay"
]

LAST_NAMES = [
    "Patel", "Sharma", "Garcia", "Brown", "Singh", "Khan", "Smith", "Johnson", "Lee", "Clark",
    "Lopez", "Walker", "Wright", "Allen", "Young", "King", "Hill", "Green", "Baker", "Adams"
]

STREETS = [
    "Maple Ave", "Oak Street", "Pine Road", "Cedar Lane", "Elm Street", "Lake Drive",
    "Hillcrest Rd", "Sunset Blvd", "Riverside Ave", "Park Lane"
]

CITIES = [
    "Springfield", "Riverton", "Lakeview", "Fairview", "Greenville", "Franklin", "Clinton",
    "Georgetown", "Arlington", "Ashland"
]

STATES = [
    "CA", "NY", "TX", "FL", "IL", "WA", "GA", "NC", "AZ", "CO"
]

MERCHANTS = {
    "grocery": ["FreshMart", "Daily Market", "Green Basket", "City Grocers"],
    "fuel": ["FuelWay", "QuickFuel", "Metro Gas", "RoadStar Fuel"],
    "dining": ["Pasta House", "Taco Corner", "Bistro 24", "Spice Grill"],
    "utilities": ["Metro Power", "WaterWorks", "NetStream", "HomeGas"],
    "travel": ["SkyWays", "Metro Rail", "City Taxi", "Coastline Hotels"],
    "shopping": ["BrightMall", "Urban Outfit", "Value Hub", "Trend Street"],
    "health": ["HealthPlus", "City Pharmacy", "Care Clinic", "Wellness Lab"],
    "entertainment": ["MoviePlex", "MusicBox", "Game Zone", "City Arena"],
    "transfer": ["Bank Transfer", "QuickPay", "Wire Hub", "PayLink"],
    "atm": ["ATM Cash", "ATM Downtown", "ATM Central", "ATM Station"],
    "salary": ["Acme Payroll", "Globex Payroll", "Initech Payroll"],
    "interest": ["Savings Interest"],
    "fee": ["Service Fee", "Monthly Fee", "Card Fee"],
    "online": ["Online Market", "ShopNow", "StreamPlus", "CloudStore"],
    "payment": ["Card Payment"],
}

AMOUNT_RANGES = {
    "grocery": (5, 150),
    "fuel": (20, 90),
    "dining": (10, 120),
    "utilities": (30, 300),
    "travel": (120, 1500),
    "shopping": (15, 400),
    "health": (10, 250),
    "entertainment": (8, 150),
    "transfer": (50, 1200),
    "atm": (20, 200),
    "salary": (1000, 4500),
    "interest": (1, 40),
    "fee": (5, 35),
    "online": (15, 500),
    "payment": (100, 800),
}

SERVICES = [
    ("SRV001", "Account balance", "Accounts", "Check balances and status.", "Balances for all accounts."),
    ("SRV002", "Recent transactions", "Accounts", "View recent activity.", "Last 10 to 100 items."),
    ("SRV003", "Dispute a charge", "Cards", "Report an unauthorized charge.", "Open a dispute case."),
    ("SRV004", "Freeze or unfreeze card", "Cards", "Lock or unlock a card.", "Instant card control."),
    ("SRV005", "Replace card", "Cards", "Replace lost or stolen card.", "New card shipment."),
    ("SRV006", "Loan and EMI", "Loans", "View loan status and EMI.", "Outstanding and schedule."),
    ("SRV007", "Fees and interest", "Accounts", "Explain fees and interest.", "Last 90 days summary."),
    ("SRV008", "Update contact", "Profile", "Update phone or email.", "KYC change request."),
    ("SRV009", "Branch and ATM", "Support", "Find a branch or ATM.", "Static demo list."),
    ("SRV010", "Service request status", "Support", "Check open requests.", "Open case tracking."),
    ("SRV011", "Loan closure dispute", "Loans", "EMI charged after closure.", "Review and reverse incorrect EMI/fees."),
]

LOCATIONS = [
    ("LOC001", "branch", "Downtown Branch", "Springfield", "12 Maple Ave", "Mon-Fri 9:00-17:00", "+1-202-555-0101"),
    ("LOC002", "branch", "Riverside Branch", "Riverton", "88 River Rd", "Mon-Fri 9:00-17:00", "+1-202-555-0102"),
    ("LOC003", "branch", "Uptown Branch", "Lakeview", "42 Hillcrest Rd", "Mon-Fri 9:00-17:00", "+1-202-555-0103"),
    ("LOC004", "branch", "Eastside Branch", "Greenville", "210 Cedar Lane", "Mon-Fri 9:00-17:00", "+1-202-555-0104"),
    ("LOC101", "atm", "ATM Downtown", "Springfield", "14 Maple Ave", "24/7", ""),
    ("LOC102", "atm", "ATM Central", "Riverton", "5 Park Lane", "24/7", ""),
    ("LOC103", "atm", "ATM Station", "Lakeview", "9 Elm Street", "24/7", ""),
    ("LOC104", "atm", "ATM Mall", "Greenville", "100 Oak Street", "24/7", ""),
]

LOAN_TYPES = [
    ("auto", (5000, 25000), (24, 60), (6.5, 10.5)),
    ("home", (80000, 300000), (120, 360), (4.5, 7.5)),
    ("personal", (2000, 15000), (12, 48), (8.5, 14.0)),
]


def random_date(days_back: int) -> str:
    date = datetime.now() - timedelta(days=random.randint(1, days_back))
    return date.strftime("%Y-%m-%d")


def calc_emi(principal: float, annual_rate: float, term_months: int) -> float:
    r = annual_rate / 12 / 100
    if r == 0:
        return principal / term_months
    return principal * r * (1 + r) ** term_months / ((1 + r) ** term_months - 1)


def seed_demo(db_path: str, customer_count: int = 100, force: bool = False) -> None:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    if os.path.exists(db_path):
        if not force:
            return
        os.remove(db_path)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute(
        "CREATE TABLE customers ("
        "id TEXT PRIMARY KEY, full_name TEXT, dob TEXT, phone TEXT, email TEXT, "
        "address TEXT, kyc_status TEXT, created_at TEXT)"
    )
    cur.execute(
        "CREATE TABLE accounts ("
        "id TEXT PRIMARY KEY, customer_id TEXT, account_type TEXT, balance REAL, "
        "currency TEXT, status TEXT, opened_at TEXT)"
    )
    cur.execute(
        "CREATE TABLE transactions ("
        "id TEXT PRIMARY KEY, account_id TEXT, posted_at TEXT, amount REAL, "
        "direction TEXT, category TEXT, merchant TEXT, description TEXT, status TEXT)"
    )
    cur.execute(
        "CREATE TABLE cards ("
        "id TEXT PRIMARY KEY, customer_id TEXT, last4 TEXT, status TEXT, "
        "limit_total REAL, limit_available REAL)"
    )
    cur.execute(
        "CREATE TABLE disputes ("
        "id TEXT PRIMARY KEY, customer_id TEXT, transaction_id TEXT, reason TEXT, "
        "status TEXT, opened_at TEXT, resolution TEXT)"
    )
    cur.execute(
        "CREATE TABLE service_requests ("
        "id TEXT PRIMARY KEY, customer_id TEXT, intent TEXT, status TEXT, "
        "created_at TEXT, notes TEXT)"
    )
    cur.execute(
        "CREATE TABLE services ("
        "id TEXT PRIMARY KEY, name TEXT, category TEXT, description TEXT, details TEXT)"
    )
    cur.execute(
        "CREATE TABLE locations ("
        "id TEXT PRIMARY KEY, type TEXT, name TEXT, city TEXT, address TEXT, "
        "hours TEXT, phone TEXT)"
    )
    cur.execute(
        "CREATE TABLE loans ("
        "id TEXT PRIMARY KEY, customer_id TEXT, loan_type TEXT, principal REAL, rate REAL, "
        "term_months INTEGER, emi_amount REAL, outstanding REAL, status TEXT, start_date TEXT)"
    )

    cur.execute("CREATE INDEX idx_accounts_customer ON accounts(customer_id)")
    cur.execute("CREATE INDEX idx_transactions_account ON transactions(account_id)")
    cur.execute("CREATE INDEX idx_transactions_posted ON transactions(posted_at)")
    cur.execute("CREATE INDEX idx_disputes_customer ON disputes(customer_id)")
    cur.execute("CREATE INDEX idx_locations_type ON locations(type)")

    cur.executemany(
        "INSERT INTO services (id, name, category, description, details) VALUES (?, ?, ?, ?, ?)",
        SERVICES,
    )
    cur.executemany(
        "INSERT INTO locations (id, type, name, city, address, hours, phone) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        LOCATIONS,
    )

    for idx in range(customer_count):
        cust_num = 1000 + idx
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)
        full_name = f"{first} {last}"
        dob = (datetime(1975, 1, 1) + timedelta(days=random.randint(0, 9000))).strftime("%Y-%m-%d")
        phone = f"+1-202-555-{random.randint(1000, 9999)}"
        email = f"{first.lower()}.{last.lower()}{cust_num}@demo-bank.com"
        address = f"{random.randint(10, 999)} {random.choice(STREETS)}, {random.choice(CITIES)}, {random.choice(STATES)}"
        kyc_status = "verified" if random.random() < 0.85 else "pending"
        created_at = datetime.now().strftime("%Y-%m-%d")

        cur.execute(
            "INSERT INTO customers (id, full_name, dob, phone, email, address, kyc_status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (f"CUST{cust_num}", full_name, dob, phone, email, address, kyc_status, created_at),
        )

        accounts = []
        balances = {}
        credit_account_id = None

        checking_id = f"CHK{cust_num}"
        accounts.append((checking_id, "checking", random.uniform(800, 6000)))

        if random.random() < 0.85:
            savings_id = f"SAV{cust_num}"
            accounts.append((savings_id, "savings", random.uniform(1200, 15000)))

        if random.random() < 0.6:
            credit_id = f"CRD{cust_num}"
            accounts.append((credit_id, "credit", random.uniform(200, 1200)))
            credit_account_id = credit_id

        for account_id, account_type, start_balance in accounts:
            balances[account_id] = start_balance
            cur.execute(
                "INSERT INTO accounts (id, customer_id, account_type, balance, currency, status, opened_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    account_id,
                    f"CUST{cust_num}",
                    account_type,
                    round(start_balance, 2),
                    "USD",
                    "active",
                    random_date(2000),
                ),
            )

        card_id = f"CARD{cust_num}"
        last4 = f"{random.randint(1000, 9999)}"
        limit_total = random.choice([1500, 2500, 4000, 6000])
        credit_balance = 0.0
        for account_id, account_type, _ in accounts:
            if account_type == "credit":
                credit_balance = balances[account_id]
        limit_available = max(limit_total - credit_balance, 0)
        cur.execute(
            "INSERT INTO cards (id, customer_id, last4, status, limit_total, limit_available) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (card_id, f"CUST{cust_num}", last4, "active", limit_total, limit_available),
        )

        if random.random() < 0.4:
            loan_type, principal_range, term_range, rate_range = random.choice(LOAN_TYPES)
            principal = random.uniform(*principal_range)
            term_months = random.randint(*term_range)
            rate = random.uniform(*rate_range)
            emi_amount = calc_emi(principal, rate, term_months)
            outstanding = principal * random.uniform(0.2, 0.9)
            loan_id = f"LN{cust_num}"
            cur.execute(
                "INSERT INTO loans (id, customer_id, loan_type, principal, rate, term_months, emi_amount, outstanding, status, start_date) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    loan_id,
                    f"CUST{cust_num}",
                    loan_type,
                    round(principal, 2),
                    round(rate, 2),
                    term_months,
                    round(emi_amount, 2),
                    round(outstanding, 2),
                    "active",
                    random_date(2000),
                ),
            )

        tx_total = random.randint(50, 100)
        transactions = []

        for _ in range(tx_total):
            account_id, account_type, _ = random.choice(accounts)
            if account_type == "credit":
                category = random.choice(["shopping", "dining", "travel", "online", "fee", "payment"])
                direction = "debit" if category != "payment" else "credit"
            else:
                category = random.choice([
                    "grocery", "fuel", "dining", "utilities", "travel", "shopping",
                    "health", "entertainment", "transfer", "atm", "salary", "interest", "fee"
                ])
                if category in ("salary", "interest"):
                    direction = "credit"
                elif category == "transfer" and random.random() < 0.35:
                    direction = "credit"
                else:
                    direction = "debit"

            merchant = random.choice(MERCHANTS.get(category, ["Bank Transfer"]))
            amount_min, amount_max = AMOUNT_RANGES.get(category, (10, 200))
            amount = round(random.uniform(amount_min, amount_max), 2)
            posted_at = random_date(180)
            tx_id = f"TX{uuid.uuid4().hex[:10].upper()}"
            description = f"{category} - {merchant}"

            transactions.append(
                (
                    tx_id,
                    account_id,
                    posted_at,
                    amount,
                    direction,
                    category,
                    merchant,
                    description,
                    "posted",
                )
            )

            if account_type == "credit":
                if direction == "debit":
                    balances[account_id] += amount
                else:
                    balances[account_id] = max(balances[account_id] - amount, 0)
            else:
                if direction == "debit":
                    balances[account_id] -= amount
                else:
                    balances[account_id] += amount

        cur.executemany(
            "INSERT INTO transactions (id, account_id, posted_at, amount, direction, category, merchant, description, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            transactions,
        )

        for account_id, _, _ in accounts:
            updated_balance = round(balances[account_id], 2)
            if updated_balance < 0 and account_id.startswith("SAV"):
                updated_balance = abs(updated_balance) + 50
            cur.execute(
                "UPDATE accounts SET balance = ? WHERE id = ?",
                (updated_balance, account_id),
            )

        if credit_account_id:
            credit_balance = balances.get(credit_account_id, 0)
            limit_available = max(limit_total - credit_balance, 0)
            cur.execute(
                "UPDATE cards SET limit_available = ? WHERE id = ?",
                (limit_available, card_id),
            )

        if random.random() < 0.15:
            candidates = [
                tx for tx in transactions
                if tx[5] in ("online", "travel", "shopping") and tx[4] == "debit" and tx[3] > 150
            ]
            if candidates:
                pick = random.choice(candidates)
                dispute_id = f"DSP{uuid.uuid4().hex[:8].upper()}"
                opened_at = random_date(60)
                status = "open" if random.random() < 0.7 else "resolved"
                resolution = "refund issued" if status == "resolved" else ""
                cur.execute(
                    "INSERT INTO disputes (id, customer_id, transaction_id, reason, status, opened_at, resolution) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (dispute_id, f"CUST{cust_num}", pick[0], "unauthorized", status, opened_at, resolution),
                )

        if random.random() < 0.2:
            req_id = f"REQ{uuid.uuid4().hex[:8].upper()}"
            intent = random.choice(["card_replacement", "address_update", "fee_query", "dispute_charge"])
            created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                "INSERT INTO service_requests (id, customer_id, intent, status, created_at, notes) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (req_id, f"CUST{cust_num}", intent, "open", created_at, ""),
            )

    conn.commit()
    conn.close()


def main() -> None:
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "banking_demo.db")
    seed_demo(db_path, customer_count=100, force=True)
    print(f"Seeded demo DB at {db_path}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Overwrite existing DB")
    parser.add_argument("--count", type=int, default=100, help="Number of customers")
    args = parser.parse_args()

    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "banking_demo.db")
    seed_demo(db_path, customer_count=args.count, force=args.force)
    print(f"Seeded {args.count} customers into {db_path}")
