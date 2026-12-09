import { lazy } from "react";
import { Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import DashboardLayout from "./layouts/DashboardLayout";
import StoreLayout from "./layouts/StoreLayout";
import LoginPage from "./pages/LoginPage";
import NotFoundPage from "./pages/NotFoundPage";

// Storefront
const HomePage = lazy(() => import("./pages/store/HomePage"));
const CatalogPage = lazy(() => import("./pages/store/CatalogPage"));
const ProductDetailPage = lazy(() => import("./pages/store/ProductDetailPage"));
const CartPage = lazy(() => import("./pages/store/CartPage"));
const MyOrdersPage = lazy(() => import("./pages/store/MyOrdersPage"));
const StoreLoginPage = lazy(() => import("./pages/store/StoreLoginPage"));
const MonitoringPage = lazy(() => import("./pages/MonitoringPage"));
// Admin
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const ProductsPage = lazy(() => import("./pages/ProductsPage"));
const InventoryPage = lazy(() => import("./pages/InventoryPage"));
const OrdersPage = lazy(() => import("./pages/OrdersPage"));
const CustomersPage = lazy(() => import("./pages/CustomersPage"));
const SupportPage = lazy(() => import("./pages/SupportPage"));
const DocumentsPage = lazy(() => import("./pages/DocumentsPage"));
const ChatPage = lazy(() => import("./pages/ChatPage"));

export default function App() {
  return (
    <Routes>
      <Route element={<StoreLayout />}>
        <Route index element={<HomePage />} />
        <Route path="products" element={<CatalogPage />} />
        <Route path="product/:id" element={<ProductDetailPage />} />
        <Route path="cart" element={<CartPage />} />
        <Route path="login" element={<StoreLoginPage />} />
        <Route path="orders" element={<ProtectedRoute><MyOrdersPage /></ProtectedRoute>} />
      </Route>

      <Route path="/admin/login" element={<LoginPage />} />
      <Route
        path="/admin"
        element={<ProtectedRoute role="admin" loginPath="/admin/login"><DashboardLayout /></ProtectedRoute>}
        
      >
      <Route path="monitoring" element={<MonitoringPage />} />
        <Route index element={<DashboardPage />} />
        <Route path="products" element={<ProductsPage />} />
        <Route path="inventory" element={<InventoryPage />} />
        <Route path="orders" element={<OrdersPage />} />
        <Route path="customers" element={<CustomersPage />} />
        <Route path="support" element={<SupportPage />} />
        <Route path="documents" element={<DocumentsPage />} />
        <Route path="chat" element={<ChatPage />} />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}