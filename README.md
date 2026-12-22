# Prowider Mini: Lead Generation and Automatic Distribution

- Live demo: https://prowider-leads-beta.vercel.app
- API docs (Swagger): https://provider-api-hh6b.onrender.com/docs
- Repository: https://github.com/Sahil-006/neondb

The backend runs on a free Render instance that sleeps when idle, so the first request can take about a minute.

## Stack
Next.js (frontend, Vercel) · FastAPI + SQLAlchemy (backend, Render) · PostgreSQL (Neon) · Alembic

## Setup
Needs Python 3.12+, Node.js 20+ and an empty PostgreSQL database.

Create `backend/.env`:

```
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST/DBNAME?sslmode=require
WEBHOOK_SECRET=<long random string>
ADMIN_KEY=<another long random string>
```

Backend:

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head           # creates tables, 3 services, 8 providers
fastapi dev app/main.py        # http://127.0.0.1:8000
```

Frontend (second terminal):

```bash
cd frontend
npm install
npm run dev                    # http://localhost:3000
```

The frontend forwards `/api/*` to `BACKEND_URL` (default `http://127.0.0.1:8000`).

## Deployment
| Part | Host | Settings |
|---|---|---|
| Database | Neon (Singapore) | Run `alembic upgrade head` once |
| Backend | Render web service | Root `backend`; build `pip install -r requirements.txt`; start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; env vars as above |
| Frontend | Vercel | Root `frontend`; env `BACKEND_URL` |

## Pages
- `/request-service`: customer enquiry form
- `/dashboard`: all providers, search, service filter, pagination, live updates
- `/test-tools`: bulk leads, payment simulation, pending list and retries (needs the admin key)

## API
| Method and path | Purpose |
|---|---|
| `POST /api/leads` | `{name, mobile, city, service_id, description}`; 201, 409 duplicate, 422 invalid |
| `GET /api/providers` | Quota, remaining and total leads per provider |
| `GET /api/providers/{id}/leads` | `search`, `service_id`, `page`, `page_size` |
| `GET /api/providers/stamp` | Changes when assignments or quota usage change |
| `POST /api/subscribe` | `{provider_id}`; creates a pending payment |
| `POST /api/webhook/payment-success` | `{event_id, payment_id, type}` with `X-Signature` |
| `POST /api/test/generate-leads` * | `{count: 1, 10 or 20, service_id?, fail_notifications?}` |
| `POST /api/test/simulate-payment` * | `{payment_id, scenario}` |
| `GET /api/test/pending` * | Pending allocations and unsent notifications |
| `POST /api/test/retry-allocations` * | Retry pending leads |
| `POST /api/test/retry-notifications` * | Retry unsent notifications |
| `GET /api/payments/{provider_id}` * | Subscription state and payment event history |

\* Requires the `x-admin-key` header.

## Database design
| Table | Holds | Key constraints |
|---|---|---|
| `services`, `providers` | Master data, active flag, quota | unique name |
| `provider_services` | Who offers what, mandatory flag | PK (provider, service) |
| `provider_usage` | Leads used per calendar month | PK (provider, month); `used` 0 to 10 |
| `rotation_state` | Last rotating provider picked per service | PK service |
| `leads` | Enquiries, status, pending reason | unique (mobile, service) |
| `lead_assignments` | Lead to provider, notification state | PK (lead, provider) |
| `payments` | Subscription payments | status |
| `payment_events` | Webhook history | unique `event_id` |

## Allocation algorithm
1. Take the mandatory providers for the service (S1: P1; S2: P5; S3: P1 and P4).
2. If any is inactive or out of quota, save the lead as **pending** with the reason.
3. Fill the remaining places round-robin from the service's other providers, starting after the last one picked and skipping ineligible ones. The position is stored in the database, so it survives restarts.
4. If three providers cannot be filled, the lead stays pending. Partial assignments are never written.

## Concurrency
- Saving the lead, updating quotas, writing assignments and moving the rotation happen in **one transaction**.
- Each allocation locks the provider rows in a fixed order (`SELECT ... FOR UPDATE`), so allocations run one at a time and cannot oversubscribe a quota.
- Duplicate enquiries and duplicate assignments are blocked by database constraints, not only by code. Mobile numbers are normalised first.

## Webhook security and idempotency
- The signature is HMAC-SHA256 of the raw request body with `WEBHOOK_SECRET`, compared in constant time.
- The payment row is locked while an event is processed, and `event_id` is unique, so a repeated event is ignored.
- A payment that already succeeded can never reset the quota again, even with a new event ID.
- A successful payment resets the current month's usage to 0. Failed payments are recorded and change nothing else.

## Notification recovery
Notifications are sent after the lead is committed. A failure is stored with its error and attempt count; retrying only updates existing assignments. **Emails are simulated (logged).**

## Assumptions and limitations
- "Without selecting any Service" is read as "without selecting a provider", since Service Type is a listed field.
- The dashboard is a common testing view without login, as the assignment allows.
- Live updates use polling every 4 seconds (paused in background tabs).
- Pending leads are retried from the test tools, not automatically.
- Allocation is serialised for correctness, which limits throughput at large scale.
