import os
import json
import sqlite3
import asyncio
import re
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from seed import seed_demo

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_ROOT, "data", "banking_demo.db")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")

app = FastAPI(title="Banking Assistant")
app.mount("/static", StaticFiles(directory=os.path.join(APP_ROOT, "static")), name="static")

response_cache: Dict[str, str] = {}
MAX_CACHE = 200

SYSTEM_PROMPT = (
    "You are a fast banking assistant for a demo bank.\n"
    "Use only the provided data.\n"
    "Reply in 4-6 short bullet lines. Each line under 90 chars.\n"
    "Be concise and helpful.\n"
    "End with: Options: [1] ... [2] ... [3] ...\n"
    "If data is missing, say what is missing and suggest options.\n"
)

MERCHANT_KEYWORDS = [
    "freshmart", "daily market", "quickfuel", "metro gas", "pasta house",
    "bistro 24", "metro power", "waterworks", "skyways", "city taxi",
    "brightmall", "urban outfit", "healthplus", "movieplex", "online market",
    "shopnow", "cloudstore", "streamplus", "game zone", "netstream",
]

OPTIONS_BY_INTENT = {
    "account_balance": ["Recent 10", "Dispute last", "Card status"],
    "recent_transactions": ["Balance", "Dispute last", "Services"],
    "dispute_charge": ["Dispute status", "Freeze card", "Recent 10"],
    "freeze_card": ["Unfreeze card", "Card status", "Dispute last"],
    "unfreeze_card": ["Card status", "Recent 10", "Services"],
    "replace_card": ["Card status", "Services", "Balance"],
    "loan_emi": ["Balance", "Recent 10", "Services"],
    "loan_closure_dispute": ["Dispute status", "Services", "Recent 10"],
    "fees_interest": ["Recent 10", "Dispute last", "Services"],
    "contact_update": ["Balance", "Recent 10", "Services"],
    "branch_atm": ["Services", "Balance", "Recent 10"],
    "service_request_status": ["Recent 10", "Services", "Balance"],
    "service_info": ["Balance", "Recent 10", "Dispute last"],
    "dispute_status": ["Dispute last", "Recent 10", "Services"],
    "card_status": ["Freeze card", "Unfreeze card", "Replace card"],
    "general": ["Balance", "Recent 10", "Services"],
}

LLM_OPTIONS = {
    "temperature": 0.2,
    "num_predict": 200,
    "num_ctx": 2048,
    "top_p": 0.9,
}


def ensure_db() -> None:
    if not os.path.exists(DB_PATH):
        seed_demo(DB_PATH, customer_count=100)
        return
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.execute("SELECT COUNT(*) FROM customers")
            count = cur.fetchone()[0]
            cur = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='locations'"
            )
            has_locations = cur.fetchone() is not None
        if count < 100 or not has_locations:
            seed_demo(DB_PATH, customer_count=100, force=True)
    except sqlite3.Error:
        seed_demo(DB_PATH, customer_count=100, force=True)


@app.on_event("startup")
async def on_startup() -> None:
    ensure_db()


def db_fetch_all(sql: str, params: Tuple = ()) -> List[Dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]


def db_fetch_one(sql: str, params: Tuple = ()) -> Optional[Dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row else None


def db_execute(sql: str, params: Tuple = ()) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(sql, params)
        conn.commit()


def get_customers() -> List[Dict]:
    return db_fetch_all("SELECT id, full_name FROM customers ORDER BY id")


def get_customer(customer_id: str) -> Optional[Dict]:
    return db_fetch_one(
        "SELECT id, full_name, phone, email, kyc_status FROM customers WHERE id = ?",
        (customer_id,),
    )


def get_accounts(customer_id: str) -> List[Dict]:
    return db_fetch_all(
        "SELECT id, account_type, balance, currency, status FROM accounts "
        "WHERE customer_id = ? ORDER BY account_type",
        (customer_id,),
    )


def get_card(customer_id: str) -> Optional[Dict]:
    return db_fetch_one(
        "SELECT id, last4, status, limit_total, limit_available FROM cards "
        "WHERE customer_id = ?",
        (customer_id,),
    )


def update_card_status(customer_id: str, status: str) -> None:
    db_execute(
        "UPDATE cards SET status = ? WHERE customer_id = ?",
        (status, customer_id),
    )


def update_customer_contact(
    customer_id: str,
    phone: Optional[str] = None,
    email: Optional[str] = None,
) -> None:
    if phone and email:
        db_execute(
            "UPDATE customers SET phone = ?, email = ? WHERE id = ?",
            (phone, email, customer_id),
        )
        return
    if phone:
        db_execute(
            "UPDATE customers SET phone = ? WHERE id = ?",
            (phone, customer_id),
        )
        return
    if email:
        db_execute(
            "UPDATE customers SET email = ? WHERE id = ?",
            (email, customer_id),
        )


def get_loans(customer_id: str) -> List[Dict]:
    return db_fetch_all(
        "SELECT id, loan_type, principal, rate, term_months, emi_amount, "
        "outstanding, status, start_date FROM loans WHERE customer_id = ?",
        (customer_id,),
    )


def get_services() -> List[Dict]:
    return db_fetch_all(
        "SELECT id, name, category, description FROM services ORDER BY id"
    )


def get_locations(location_type: Optional[str] = None) -> List[Dict]:
    if location_type:
        return db_fetch_all(
            "SELECT id, type, name, city, address, hours, phone FROM locations "
            "WHERE type = ? ORDER BY name",
            (location_type,),
        )
    return db_fetch_all(
        "SELECT id, type, name, city, address, hours, phone FROM locations "
        "ORDER BY type, name"
    )


def get_disputes(customer_id: str) -> List[Dict]:
    return db_fetch_all(
        "SELECT id, transaction_id, reason, status, opened_at FROM disputes "
        "WHERE customer_id = ? ORDER BY opened_at DESC",
        (customer_id,),
    )


def get_service_requests(customer_id: str) -> List[Dict]:
    return db_fetch_all(
        "SELECT id, intent, status, created_at FROM service_requests "
        "WHERE customer_id = ? ORDER BY created_at DESC",
        (customer_id,),
    )


def get_transactions(
    customer_id: str,
    limit: int = 10,
    category: Optional[str] = None,
    merchant: Optional[str] = None,
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
) -> List[Dict]:
    sql = (
        "SELECT t.id, t.posted_at, t.amount, t.direction, t.category, t.merchant, "
        "t.description, t.status, a.account_type "
        "FROM transactions t "
        "JOIN accounts a ON a.id = t.account_id "
        "WHERE a.customer_id = ?"
    )
    params: List = [customer_id]

    if category:
        sql += " AND t.category = ?"
        params.append(category)
    if merchant:
        sql += " AND lower(t.merchant) LIKE ?"
        params.append(f"%{merchant.lower()}%")
    if min_amount is not None:
        sql += " AND t.amount >= ?"
        params.append(min_amount)
    if max_amount is not None:
        sql += " AND t.amount <= ?"
        params.append(max_amount)
    if from_date:
        sql += " AND t.posted_at >= ?"
        params.append(from_date)
    if to_date:
        sql += " AND t.posted_at <= ?"
        params.append(to_date)

    sql += " ORDER BY t.posted_at DESC LIMIT ?"
    params.append(limit)
    return db_fetch_all(sql, tuple(params))


def create_dispute(customer_id: str, transaction_id: str, reason: str) -> str:
    dispute_id = f"DSP{uuid.uuid4().hex[:8].upper()}"
    opened_at = datetime.now().strftime("%Y-%m-%d")
    db_execute(
        "INSERT INTO disputes (id, customer_id, transaction_id, reason, status, opened_at, resolution) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (dispute_id, customer_id, transaction_id, reason, "open", opened_at, ""),
    )
    return dispute_id


def create_service_request(customer_id: str, intent: str, notes: str) -> str:
    request_id = f"REQ{uuid.uuid4().hex[:8].upper()}"
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db_execute(
        "INSERT INTO service_requests (id, customer_id, intent, status, created_at, notes) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (request_id, customer_id, intent, "open", created_at, notes),
    )
    return request_id


def format_money(amount: float, currency: str = "USD") -> str:
    return f"{currency} {amount:,.2f}"


def is_loan_closure_dispute(message: str) -> bool:
    m = message.lower()
    loan_terms = any(term in m for term in ["loan", "emi", "foreclosure"])
    closure_terms = any(term in m for term in [
        "fully paid", "full payment", "loan closed", "loan closure",
        "after closure", "after full payment", "closed the loan"
    ])
    dispute_terms = any(term in m for term in [
        "wrong", "wrongful", "dispute", "refund", "reversal", "incorrect"
    ])
    is_long = len(m) >= 200
    return loan_terms and (closure_terms or (dispute_terms and is_long))


def extract_closure_date(message: str) -> Optional[str]:
    match = re.search(
        r"(?:paid|payment|closed)[^\n]{0,80}?(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})",
        message,
        flags=re.IGNORECASE,
    )
    if match:
        return match.group(1)
    return None


def build_loan_dispute_lines(message: str, request_id: str) -> List[str]:
    closure_date = extract_closure_date(message)
    lines = [f"Case opened: {request_id}"]
    if closure_date:
        lines.append(f"Closure date mentioned: {closure_date}")
    else:
        lines.append("We will verify the loan closure date and EMI status.")
    lines.append("We will reconcile EMI/interest/GST/foreclosure postings after closure.")
    lines.append("Invalid debits will be reversed; refund breakdown shared.")
    lines.append("System record corrected; future charges blocked.")
    lines.append("Updates within 3-5 business days.")
    return lines


def format_fast_response(lines: List[str], options: List[str]) -> str:
    bullets = [f"- {line}" for line in lines[:6]]
    if len(options) >= 3:
        bullets.append(f"Options: [1] {options[0]} [2] {options[1]} [3] {options[2]}")
    return "\n".join(bullets)


def detect_intent(message: str) -> str:
    m = message.lower()
    if is_loan_closure_dispute(message):
        return "loan_closure_dispute"
    if any(word in m for word in ["dispute status", "chargeback status", "fraud status"]):
        return "dispute_status"
    if any(word in m for word in ["service request status", "request status", "service status", "case status", "complaint status"]):
        return "service_request_status"
    if any(word in m for word in ["dispute", "chargeback", "fraud", "unauthorized", "not mine", "scam"]):
        return "dispute_charge"
    if any(word in m for word in ["freeze", "lock card", "block card"]):
        return "freeze_card"
    if any(word in m for word in ["unfreeze", "unlock card"]):
        return "unfreeze_card"
    if any(word in m for word in ["replace card", "replacement", "lost card", "stolen card", "new card"]):
        return "replace_card"
    if any(word in m for word in ["loan", "emi", "installment", "payoff", "repayment"]):
        return "loan_emi"
    if any(word in m for word in ["fee", "fees", "interest", "charges", "annual fee"]):
        return "fees_interest"
    if any(word in m for word in ["branch", "atm", "cash machine", "cashpoint", "nearest atm"]):
        return "branch_atm"
    if any(word in m for word in ["balance", "available", "funds", "account summary"]):
        return "account_balance"
    if any(word in m for word in ["transaction", "recent", "statement", "spent", "purchase"]):
        return "recent_transactions"
    if "card" in m and any(word in m for word in ["limit", "status", "available"]):
        return "card_status"
    if any(word in m for word in ["kyc", "update", "change address", "change phone", "change email", "address", "phone", "email"]):
        return "contact_update"
    if any(word in m for word in ["service", "services", "help", "what can you do", "product"]):
        return "service_info"
    return "general"


def extract_amount(message: str) -> Optional[float]:
    match = re.search(r"(\d+(?:\.\d+)?)", message.replace(",", ""))
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def extract_email(message: str) -> Optional[str]:
    match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", message)
    return match.group(0) if match else None


def extract_phone(message: str) -> Optional[str]:
    match = re.search(r"(\+?\d[\d\s().-]{8,}\d)", message)
    if not match:
        return None
    raw = match.group(1).strip()
    digits = re.sub(r"\D", "", raw)
    if len(digits) < 10:
        return None
    return f"+{digits}" if raw.startswith("+") else digits


def extract_merchant(message: str) -> Optional[str]:
    m = message.lower()
    for key in MERCHANT_KEYWORDS:
        if key in m:
            return key
    return None


def find_transaction_for_dispute(
    customer_id: str,
    amount: Optional[float] = None,
    merchant: Optional[str] = None,
) -> Optional[Dict]:
    sql = (
        "SELECT t.id, t.posted_at, t.amount, t.category, t.merchant, t.direction "
        "FROM transactions t "
        "JOIN accounts a ON a.id = t.account_id "
        "WHERE a.customer_id = ? AND t.direction = 'debit'"
    )
    params: List = [customer_id]

    if amount is not None:
        sql += " AND t.amount >= ? AND t.amount <= ?"
        params.extend([amount - 1, amount + 1])
    if merchant:
        sql += " AND lower(t.merchant) LIKE ?"
        params.append(f"%{merchant.lower()}%")

    sql += " ORDER BY t.posted_at DESC LIMIT 1"
    return db_fetch_one(sql, tuple(params))


def summary_accounts(accounts: List[Dict]) -> str:
    if not accounts:
        return "No accounts found."
    lines = ["Account balances:"]
    for acct in accounts:
        lines.append(
            f"{acct['account_type'].title()}: {format_money(acct['balance'], acct['currency'])} "
            f"({acct['status']})"
        )
    return "\n".join(lines)


def summary_transactions(transactions: List[Dict]) -> str:
    if not transactions:
        return "No transactions found."
    lines = ["Recent transactions:"]
    for tx in transactions:
        sign = "-" if tx["direction"] == "debit" else "+"
        lines.append(
            f"{tx['posted_at']} {sign}{tx['amount']:.2f} {tx['merchant']} ({tx['category']})"
        )
    return "\n".join(lines)


def summary_card(card: Optional[Dict]) -> str:
    if not card:
        return "No card found for this customer."
    lines = ["Card status:"]
    lines.append(f"Last4 {card['last4']} | {card['status']}")
    lines.append(
        f"Limit {format_money(card['limit_total'])} | Available {format_money(card['limit_available'])}"
    )
    return "\n".join(lines)


def summary_loans(loans: List[Dict]) -> str:
    if not loans:
        return "No active loans found."
    lines = ["Loan status:"]
    for loan in loans:
        lines.append(
            f"{loan['loan_type'].title()} loan | EMI {format_money(loan['emi_amount'])} | "
            f"Outstanding {format_money(loan['outstanding'])}"
        )
    return "\n".join(lines)


def summary_services(services: List[Dict]) -> str:
    if not services:
        return "No services found."
    lines = ["Services:"]
    for svc in services[:8]:
        lines.append(f"{svc['name']} - {svc['description']}")
    return "\n".join(lines)


def summary_locations(locations: List[Dict]) -> str:
    if not locations:
        return "No branch or ATM locations found."
    lines = ["Locations:"]
    for loc in locations[:6]:
        phone = f" | {loc['phone']}" if loc.get("phone") else ""
        lines.append(
            f"{loc['type'].title()} {loc['name']} - {loc['city']} | {loc['address']}{phone}"
        )
    return "\n".join(lines)


def summary_disputes(disputes: List[Dict]) -> str:
    if not disputes:
        return "No disputes found."
    lines = ["Disputes:"]
    for dispute in disputes[:5]:
        lines.append(
            f"{dispute['id']} | {dispute['status']} | {dispute['opened_at']}"
        )
    return "\n".join(lines)


def summary_service_requests(requests: List[Dict]) -> str:
    if not requests:
        return "No service requests found."
    lines = ["Service requests:"]
    for request in requests[:5]:
        lines.append(
            f"{request['id']} | {request['intent']} | {request['status']} | {request['created_at']}"
        )
    return "\n".join(lines)


def summary_fees(customer_id: str) -> str:
    rows = db_fetch_all(
        "SELECT t.category, SUM(t.amount) AS total "
        "FROM transactions t "
        "JOIN accounts a ON a.id = t.account_id "
        "WHERE a.customer_id = ? AND t.category IN ('fee', 'interest') "
        "AND t.posted_at >= date('now', '-90 day') "
        "GROUP BY t.category",
        (customer_id,),
    )
    if not rows:
        return "No recent fees or interest charges."
    lines = ["Last 90 days:"]
    for row in rows:
        lines.append(f"{row['category']}: {format_money(row['total'])}")
    return "\n".join(lines)


def handle_intent(
    intent: str,
    customer_id: str,
    message: str,
) -> Tuple[str, List[str], Optional[str]]:
    options = OPTIONS_BY_INTENT.get(intent, OPTIONS_BY_INTENT["general"])

    if intent == "account_balance":
        accounts = get_accounts(customer_id)
        return summary_accounts(accounts), options, None

    if intent == "recent_transactions":
        amount = extract_amount(message)
        merchant = extract_merchant(message)
        txs = get_transactions(
            customer_id,
            limit=8,
            merchant=merchant,
            min_amount=amount - 1 if amount else None,
            max_amount=amount + 1 if amount else None,
        )
        return summary_transactions(txs), options, None

    if intent == "loan_closure_dispute":
        request_id = create_service_request(customer_id, "loan_closure_dispute", message)
        lines = build_loan_dispute_lines(message, request_id)
        summary = "\n".join(lines)
        return summary, options, format_fast_response(lines, options)

    if intent == "service_request_status":
        requests = get_service_requests(customer_id)
        return summary_service_requests(requests), options, None

    if intent == "dispute_charge":
        amount = extract_amount(message)
        merchant = extract_merchant(message)
        tx = find_transaction_for_dispute(customer_id, amount=amount, merchant=merchant)
        if not tx:
            return "No matching transaction found. Share amount or merchant.", options, None
        dispute_id = create_dispute(customer_id, tx["id"], "customer dispute")
        create_service_request(customer_id, "dispute_charge", message)
        summary = (
            "Dispute opened.\n"
            f"Case {dispute_id}\n"
            f"Tx {tx['posted_at']} {tx['merchant']} {format_money(tx['amount'])}"
        )
        return summary, options, None

    if intent == "freeze_card":
        card = get_card(customer_id)
        if not card:
            return "No card found for this customer.", options, None
        update_card_status(customer_id, "frozen")
        create_service_request(customer_id, "freeze_card", message)
        return "Card frozen. Your card is now locked for new charges.", options, None

    if intent == "unfreeze_card":
        card = get_card(customer_id)
        if not card:
            return "No card found for this customer.", options, None
        update_card_status(customer_id, "active")
        create_service_request(customer_id, "unfreeze_card", message)
        return "Card active. Your card is now unlocked.", options, None

    if intent == "replace_card":
        card = get_card(customer_id)
        if not card:
            return "No card found for this customer.", options, None
        update_card_status(customer_id, "replacement_pending")
        request_id = create_service_request(customer_id, "replace_card", message)
        return f"Replacement requested. Case {request_id}.", options, None

    if intent == "loan_emi":
        loans = get_loans(customer_id)
        return summary_loans(loans), options, None

    if intent == "fees_interest":
        return summary_fees(customer_id), options, None

    if intent == "contact_update":
        email = extract_email(message)
        phone = extract_phone(message)
        if not email and not phone:
            request_id = create_service_request(customer_id, "contact_update", message)
            summary = (
                f"Contact update request opened. Case {request_id}.\n"
                "Share new phone or email to complete the update."
            )
            return summary, options, None
        update_customer_contact(customer_id, phone=phone, email=email)
        request_id = create_service_request(customer_id, "contact_update", message)
        lines = ["Contact details updated."]
        if phone:
            lines.append(f"Phone set to {phone}.")
        if email:
            lines.append(f"Email set to {email}.")
        lines.append(f"Case {request_id} logged for audit.")
        return "\n".join(lines), options, None

    if intent == "branch_atm":
        location_type = None
        if "atm" in message.lower():
            location_type = "atm"
        if "branch" in message.lower():
            location_type = "branch" if location_type is None else None
        locations = get_locations(location_type)
        return summary_locations(locations), options, None

    if intent == "service_info":
        services = get_services()
        return summary_services(services), options, None

    if intent == "dispute_status":
        disputes = get_disputes(customer_id)
        return summary_disputes(disputes), options, None

    if intent == "card_status":
        card = get_card(customer_id)
        return summary_card(card), options, None

    services = get_services()
    return summary_services(services), options, None


def build_messages(
    user_message: str,
    customer: Optional[Dict],
    tool_summary: str,
    options: List[str],
) -> List[Dict[str, str]]:
    if customer:
        customer_label = f"{customer['full_name']} ({customer['id']})"
    else:
        customer_label = "Unknown customer"
    payload = (
        f"Customer: {customer_label}\n"
        f"User message: {user_message}\n"
        f"Data:\n{tool_summary}\n"
        f"Options: {', '.join(options)}"
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": payload},
    ]


def fallback_response(tool_summary: str, options: List[str]) -> str:
    lines: List[str] = []
    for line in tool_summary.splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        if not cleaned.startswith("-"):
            cleaned = f"- {cleaned}"
        lines.append(cleaned)
        if len(lines) >= 5:
            break
    if len(options) >= 3:
        lines.append(f"Options: [1] {options[0]} [2] {options[1]} [3] {options[2]}")
    return "\n".join(lines)


class OllamaClient:
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=10.0))

    async def stream_chat(self, messages: List[Dict[str, str]], options: Optional[Dict] = None):
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "options": options or {},
        }
        async with self.client.stream("POST", f"{self.base_url}/api/chat", json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line:
                    continue
                data = json.loads(line)
                token = data.get("message", {}).get("content", "")
                if token:
                    yield token
                if data.get("done"):
                    break

    async def close(self) -> None:
        await self.client.aclose()


ollama_client = OllamaClient(OLLAMA_URL, OLLAMA_MODEL)


@app.on_event("shutdown")
async def on_shutdown() -> None:
    await ollama_client.close()


@app.get("/")
async def root() -> FileResponse:
    return FileResponse(os.path.join(APP_ROOT, "static", "index.html"))


@app.get("/api/customers")
async def api_customers() -> List[Dict]:
    return get_customers()


@app.get("/api/services")
async def api_services() -> List[Dict]:
    return get_services()


@app.get("/api/locations")
async def api_locations(location_type: Optional[str] = Query(None, alias="type")) -> List[Dict]:
    return get_locations(location_type)


@app.get("/api/service-requests")
async def api_service_requests(customer_id: str = Query(...)) -> List[Dict]:
    return get_service_requests(customer_id)


@app.get("/api/accounts/{customer_id}")
async def api_accounts(customer_id: str) -> List[Dict]:
    return get_accounts(customer_id)


@app.get("/api/transactions")
async def api_transactions(
    customer_id: str = Query(...),
    limit: int = Query(10, ge=1, le=100),
    category: Optional[str] = None,
    merchant: Optional[str] = None,
) -> List[Dict]:
    return get_transactions(
        customer_id=customer_id,
        limit=limit,
        category=category,
        merchant=merchant,
    )


@app.get("/api/disputes")
async def api_disputes(customer_id: str = Query(...)) -> List[Dict]:
    return get_disputes(customer_id)


@app.get("/api/loans/{customer_id}")
async def api_loans(customer_id: str) -> List[Dict]:
    return get_loans(customer_id)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    await websocket.send_text(json.dumps({"type": "status", "message": "connected"}))

    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            message = payload.get("message", "").strip()
            customer_id = payload.get("customer_id")
            if not message:
                continue
            await handle_message(websocket, message, customer_id)
    except WebSocketDisconnect:
        return


async def handle_message(websocket: WebSocket, message: str, customer_id: Optional[str]) -> None:
    customer = get_customer(customer_id) if customer_id else None
    if not customer:
        customers = get_customers()
        customer = customers[0] if customers else None

    await websocket.send_text(json.dumps({"type": "ack", "message": "Checking now..."}))

    intent = detect_intent(message)
    tool_summary, options, fast_response = handle_intent(intent, customer["id"], message)

    cache_key = f"{customer['id']}:{intent}:{message.lower().strip()}"
    if cache_key in response_cache:
        await websocket.send_text(json.dumps({"type": "bot", "message": response_cache[cache_key]}))
        return

    if fast_response:
        response_cache[cache_key] = fast_response
        await websocket.send_text(json.dumps({"type": "bot", "message": fast_response}))
        return

    message_id = uuid.uuid4().hex[:8]
    await websocket.send_text(json.dumps({"type": "bot_start", "id": message_id}))

    try:
        messages = build_messages(message, customer, tool_summary, options)
        full_response = ""
        async for token in ollama_client.stream_chat(messages, options=LLM_OPTIONS):
            full_response += token
            await websocket.send_text(
                json.dumps({"type": "bot_stream", "id": message_id, "delta": token})
            )
        await websocket.send_text(json.dumps({"type": "bot_end", "id": message_id}))
        if full_response.strip():
            response_cache[cache_key] = full_response.strip()
            if len(response_cache) > MAX_CACHE:
                response_cache.pop(next(iter(response_cache)))
    except Exception:
        fallback = fallback_response(tool_summary, options)
        await websocket.send_text(json.dumps({"type": "bot", "message": fallback}))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)
