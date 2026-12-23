import { useState } from "react";
import { isAxiosError } from "axios";
import { loginCustomer } from "./api";
import { saveSession } from "./session";
import type { User } from "./types";

interface Props {
  title: string;
  allowedRoles: string[];
  onAuthenticated: (user: User) => void;
}

export default function PortalLogin({ title, allowedRoles, onAuthenticated }: Props) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const session = await loginCustomer({ email, password });
      if (!allowedRoles.includes(session.user.role)) {
        setMessage("This account does not have permission to access this portal.");
        return;
      }
      saveSession(session);
      onAuthenticated(session.user);
    } catch (error) {
      setMessage(
        isAxiosError<{ detail?: string }>(error) && error.response?.data.detail
          ? error.response.data.detail
          : "Sign-in failed. Check your connection and try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="portal-login">
      <span className="eyebrow">MEATIFY SECURE ACCESS</span>
      <h1>{title}</h1>
      <p>Sign in with your MEATIFY account to continue.</p>
      <form onSubmit={submit}>
        <label>Email<input type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
        <label>Password<input type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
        {message && <p className="portal-error" role="alert">{message}</p>}
        <button className="primary-button" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>
      </form>
      <a className="portal-return" href="/">Return to shop</a>
    </section>
  );
}
