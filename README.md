# Stockwise — Smart Inventory Reordering and Management System

A server-rendered Flask application backed by SQLite. No Node.js, database server or paid API required.

## Run on Windows

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000 and create an administrator account. Add a supplier, then a product with stock and reorder thresholds. Unit costs are entered in paise (10000 = ₹100). SQLite and the session key are created under the ignored `instance` directory.

## Workflow

Record inbound and outbound movements, review low-stock recommendations, create purchase orders, and receive or cancel them. Receiving updates stock atomically. Pending purchases reduce recommended order quantities. CSV export provides a current inventory snapshot. The reorder engine uses configurable thresholds, not machine learning.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

GitHub Actions runs the same suite. This is a local single-admin application. Before public hosting, provision the administrator privately, use a production WSGI server, HTTPS, secure cookies, rate limiting and database backups. No supplier emails are sent automatically.

## Extended inventory operations

- Open `/home` for the public homepage. The existing dashboard remains at `/` and `/dashboard`.
- **Bulk Operations:** paste catalog CSV or physical count CSV. A whole import is rejected if any row fails validation. The catalog import uses existing supplier names; opening stock and count adjustments create ledger entries.
- **Budget Planning:** enter a budget in paise and a pack size. Review the allocated quantities, then submit to create pending purchase orders. Allocation prioritizes lower on-hand stock and accounts for pending receipts.
- **Inventory Insights:** review stock ledger discrepancies, outbound activity and estimated coverage, and supplier purchase totals.

The regression scenario files under `tests/scenarios` contain generated, explicit test vectors for reorder quantities, budget constraints and physical counts. Regenerate deterministically from the project root with `python scripts/generate_regression_vectors.py`. Run the full test suite using the existing unittest command. These vectors are test fixtures, not production application logic.
