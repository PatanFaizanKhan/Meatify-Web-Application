import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import AdminDashboard from "./AdminDashboard";
import App from "./App";
import CustomerLoginPage from "./CustomerLoginPage";
import CustomerPasswordResetPage from "./CustomerPasswordResetPage";
import DeliveryPortal from "./DeliveryPortal";
import FooterInfoPage from "./FooterInfoPage";
import OrdersPage from "./OrdersPage";
import ProductDetailsPage from "./ProductDetailsPage";
import "./styles.css";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 30_000 } },
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<App />} />
          <Route path="/login" element={<CustomerLoginPage />} />
          <Route path="/reset-password" element={<CustomerPasswordResetPage />} />
          <Route path="/account" element={<OrdersPage />} />
          <Route path="/information/:slug" element={<FooterInfoPage />} />
          <Route path="/products/:slug" element={<ProductDetailsPage />} />
          <Route path="/admin" element={<AdminDashboard />} />
          <Route path="/delivery" element={<DeliveryPortal />} />
          <Route path="/admin/login" element={<AdminDashboard />} />
          <Route path="/delivery/login" element={<DeliveryPortal />} />
          <Route path="*" element={<App />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
