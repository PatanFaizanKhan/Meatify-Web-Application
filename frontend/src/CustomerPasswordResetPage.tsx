import { useState } from "react";
import { isAxiosError } from "axios";
import { useNavigate, useSearchParams } from "react-router-dom";
import { confirmCustomerPasswordReset } from "./api";
import { saveSession } from "./session";

export default function CustomerPasswordResetPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const token = searchParams.get("token") || "";

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) {
      setMessage("This password reset link is invalid or expired.");
      return;
    }
    if (password !== confirmation) {
      setMessage("The new passwords do not match.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const session = await confirmCustomerPasswordReset({
        token,
        new_password: password,
      });
      saveSession(session);
      navigate(
        session.user.role === "admin"
          ? "/admin"
          : session.user.role === "delivery"
            ? "/delivery"
            : "/account",
        { replace: true },
      );
    } catch (error) {
      setMessage(
        isAxiosError<{ detail?: string }>(error) && error.response?.data.detail
          ? error.response.data.detail
          : "Password reset failed. Request a new reset link and try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="portal-page customer-auth-page">
      <header className="customer-auth-header">
        <a className="brand" href="/" aria-label="MEATIFY home">
          <img className="brand-logo" src="/meatify-logo.svg" alt="" />
          <span className="brand-word">MEATIFY<span className="brand-period">.</span><small>FRESHNESS, DELIVERED</small></span>
        </a>
        <a className="customer-auth-shop-link" href="/login">Back to sign in</a>
      </header>
      <section className="customer-sign-in">
        <div className="checkout-intro">
          <h1>Choose a new password</h1>
          <p>Use at least 8 characters with an uppercase letter, a number, and a symbol.</p>
        </div>
        <form onSubmit={submit} autoComplete="off">
          <label>New password
            <input type="password" autoComplete="new-password" minLength={8} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} required />
          </label>
          <label>Confirm new password
            <input type="password" autoComplete="new-password" minLength={8} maxLength={128} value={confirmation} onChange={(event) => setConfirmation(event.target.value)} required />
          </label>
          {message && <p className="checkout-error" role="alert">{message}</p>}
          <button className="primary-button checkout-button" disabled={busy || !token}>
            {busy ? "Updating password..." : "Reset password"}
          </button>
        </form>
      </section>
    </main>
  );
}
