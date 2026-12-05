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
## Storefront 

Customer routes: `/` (home), `/products` (catalog with filters in the URL), `/product/:id`, `/cart`,
`/orders` (login required), `/login`. Admin moved to `/admin/*` (login at `/admin/login`).

- Cart: localStorage (ids and quantities only); prices and stock are re-read from the API.
- Product images: generated SVG per category. Set `image_url` (https URL or `/products/x.jpg`
  from `frontend/public/products/`) to show a real picture. Use only images you own or that are licensed.
- AI assistant widget: floating chat for signed-in users; product pages can open it with a question.