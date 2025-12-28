# UI Manual Checklist

Prereqs
- Run `python seed.py --force` after any catalog updates.
- Start server with `.\start.bat`.
- Open `http://127.0.0.1:8000`.

Checklist
- Page loads with header "Banking Assist" and status "Connected".
- Customer dropdown lists multiple customers and stays selected.
- Services panel lists "Loan closure dispute".
- Quick actions show: Balance, Recent 10, Dispute last, Freeze card, Loan EMI, Wrong EMI, Branch/ATM, Request status, Update contact, Services.
- Send "Balance" and confirm response is short bullets with Options line.
- Send "Wrong EMI" and confirm case opened + closure verification message.
- Send "Branch/ATM" and confirm locations list appears.
- Send "Request status" after opening a case and confirm it appears.
- Send "Update contact" and confirm email/phone update summary.
- Paste the long EMI email and confirm fast response appears without long delay.
- Switch customer and re-run "Recent 10" to confirm data changes.
