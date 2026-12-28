import { Navigate, useNavigate } from "react-router-dom";
import CustomerSignIn from "./CustomerSignIn";
import { readStoredUser, saveSession } from "./session";
import type { AuthSession } from "./types";

export default function CustomerLoginPage() {
  const navigate = useNavigate();
  const user = readStoredUser();

  if (user?.role === "customer") {
    return <Navigate to="/account" replace />;
  }

  function onAuthenticated(session: AuthSession) {
    saveSession(session);
    navigate("/account", { replace: true });
  }

  return (
    <main className="portal-page customer-auth-page">
      <header className="customer-auth-header">
        <a className="brand" href="/" aria-label="MEATIFY home">
          <img className="brand-logo" src="/meatify-logo.svg" alt="" />
          <span className="brand-word">MEATIFY<span className="brand-period">.</span><small>FRESHNESS, DELIVERED</small></span>
        </a>
        <a className="customer-auth-shop-link" href="/">Continue shopping</a>
      </header>
      <div className="customer-auth-intro">
        <span className="eyebrow">WELCOME TO MEATIFY</span>
        <h1>Freshness, delivered.</h1>
        <p>Sign in to manage your orders and discover fresh cuts prepared for you.</p>
      </div>
      <CustomerSignIn onAuthenticated={onAuthenticated} />
    </main>
  );
}
