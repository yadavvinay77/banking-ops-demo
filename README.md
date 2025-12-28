# Banking Assist (Ollama)

Local demo banking assistant with realistic customers, transactions, and service workflows.
Built for fast responses using Ollama and a lightweight SQLite data model.

Suggested GitHub description:
Local Ollama-powered banking assistant demo with realistic data and service workflows.

Suggested topics:
`ollama` `fastapi` `chatbot` `banking` `rag` `sqlite` `demo-data` `websocket`

## Features
- 100 demo customers with 50-100 transactions each
- Multi-account support (checking, savings, credit), cards, and loans
- End-to-end service flows:
  - Account balance and status
  - Recent transactions and filtering
  - Dispute a charge
  - Freeze/unfreeze card
  - Replace card
  - Loan and EMI status
  - Fees and interest summary
  - Update contact details
  - Branch and ATM lookup
  - Service request status
  - Loan closure dispute handling

## Architecture
- FastAPI + WebSocket server in `main.py`
- SQLite demo database seeded by `seed.py`
- Static UI in `static/index.html`
- Ollama for LLM responses (streamed for fast UI updates)

## Quick start (local)
1. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
2. Seed the demo database:
   ```powershell
   python seed.py --force
   ```
3. Run the server:
   ```powershell
   .\start.bat
   ```
4. Open:
   `http://127.0.0.1:8000`

## Configuration
Environment variables:
- `OLLAMA_URL` (default `http://127.0.0.1:11434`)
- `OLLAMA_MODEL` (default `llama3.1:8b`)

Database:
- `data/banking_demo.db`

## API endpoints
- `GET /api/customers`
- `GET /api/services`
- `GET /api/locations?type=branch|atm`
- `GET /api/service-requests?customer_id=CUST1000`
- `GET /api/accounts/{customer_id}`
- `GET /api/transactions?customer_id=CUST1000&limit=10`
- `GET /api/disputes?customer_id=CUST1000`
- `GET /api/loans/{customer_id}`
- `WS /ws` (message payload: `{ "message": "...", "customer_id": "CUST1000" }`)

## Sample prompts
- "Balance"
- "Recent 10 transactions"
- "Dispute last charge"
- "Freeze my card"
- "Loan EMI status"
- "EMI charged after loan closure"
- "Find a branch or ATM"
- "Service request status"
- "Update my email to demo.customer@example.com"

## Tests
Run the UI smoke test (server must be running):
```powershell
python tests/ui_smoke.py --base-url http://127.0.0.1:8000
```

## Docker (optional)
Build and run:
```bash
docker build -t banking-assist .
docker run -p 8000:8000 -e OLLAMA_URL=http://host.docker.internal:11434 banking-assist
```
Note: ensure Ollama is reachable from the container.

## CI/CD (GitHub Actions)
This repo includes:
- CI: install deps, seed DB, start server, run UI smoke tests
- CD: build and push a Docker image to GitHub Container Registry (on `main`)

Adjust branches and registry settings in `.github/workflows/ci.yml`.

## Demo only
This project is for demo/training use only. Do not connect to real customer data.
