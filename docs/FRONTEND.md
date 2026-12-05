# Frontend

React 18 + Vite + React Router 6. Plain CSS. No UI library.

## Run

```bash
cd frontend
npm install
cp .env.example .env     # VITE_API_URL=http://127.0.0.1:8000
npm run dev              # http://localhost:5173 (fixed port, matches backend CORS)
npm run build
```

## Structure

- `services/api.js`: fetch wrapper (Bearer token, error parsing, global 401 handling)
- `services/*Service.js`: one file per API area
- `context/`: AuthContext (JWT, admin-only), ToastContext
- `hooks/`: useFetch (loading, error, abort), useDebounce
- `components/`: DataTable, Modal, Pagination, StatCard, StatusBadge, FormField, ...
- `pages/`: Login, Dashboard, Products, Inventory, Orders, Customers, Support, Chat
- Pages are lazy loaded; an ErrorBoundary wraps the app.

## Auth

Admin accounts only. The JWT is kept in localStorage; any 401 clears it and returns to Login.
UI role checks are convenience only; the backend enforces roles on every endpoint.

## Backend endpoints added for the dashboard (admin only)

`GET /api/v1/admin/stats`, `/admin/orders`, `/admin/customers`, `/admin/inventory`, `/admin/categories`
