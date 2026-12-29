import { useState } from "react";
import { isAxiosError } from "axios";
import { changeCustomerPassword, loginCustomer } from "./api";
import { Eye, EyeOff } from "lucide-react";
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
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [temporarySession, setTemporarySession] = useState<Awaited<ReturnType<typeof loginCustomer>> | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [forgotPassword, setForgotPassword] = useState(false);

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
      if (session.user.must_change_password) {
        setTemporarySession(session);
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

  async function changeTemporaryPassword(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (newPassword !== confirmPassword) {
      setMessage("The new passwords do not match.");
      return;
    }
    if (!temporarySession) return;
    setBusy(true);
    setMessage("");
    try {
      const session = await changeCustomerPassword({
        current_password: password,
        new_password: newPassword,
      });
      saveSession(session);
      onAuthenticated(session.user);
    } catch (error) {
      setMessage(
        isAxiosError<{ detail?: string }>(error) && error.response?.data.detail
          ? error.response.data.detail
          : "Password change failed. Check your connection and try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="portal-login">
      <span className="eyebrow">MEATIFY SECURE ACCESS</span>
      <h1>{temporarySession ? "Set a new password" : title}</h1>
      <p>{temporarySession ? "Choose a new password before using this portal." : "Sign in with your MEATIFY account to continue."}</p>
      {temporarySession ? (
        <form onSubmit={changeTemporaryPassword}>
          <label>New password
            <div className="password-input-wrap">
              <input type={showNewPassword ? "text" : "password"} autoComplete="new-password" minLength={8} value={newPassword} onChange={(event) => setNewPassword(event.target.value)} required />
              <button type="button" className="password-toggle" onClick={() => setShowNewPassword((current) => !current)} aria-label={showNewPassword ? "Hide new password" : "Show new password"}>{showNewPassword ? <EyeOff size={16} /> : <Eye size={16} />}</button>
            </div>
          </label>
          <label>Confirm new password
            <div className="password-input-wrap">
              <input type={showNewPassword ? "text" : "password"} autoComplete="new-password" minLength={8} value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} required />
            </div>
          </label>
          <small>Use at least 8 characters, including an uppercase letter, a number, and a symbol.</small>
          {message && <p className="portal-error" role="alert">{message}</p>}
          <button className="primary-button" disabled={busy}>{busy ? "Updating password..." : "Change password"}</button>
        </form>
      ) : (
        <>
        {forgotPassword ? (
          <section className="portal-empty" role="status">
            <h2>Password reset</h2>
            <p>Contact your MEATIFY administrator to reset or activate your account. Password reset links are not sent by the storefront.</p>
            <button type="button" className="outline-button" onClick={() => setForgotPassword(false)}>Back to sign in</button>
          </section>
        ) : (
        <form onSubmit={submit}>
          <label>Email<input type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
          <label>Password
            <div className="password-input-wrap">
              <input type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required />
              <button type="button" className="password-toggle" onClick={() => setShowPassword((current) => !current)} aria-label={showPassword ? "Hide password" : "Show password"}>
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </label>
          {message && <p className="portal-error" role="alert">{message}</p>}
          <button className="primary-button" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>
          <button type="button" className="portal-forgot" onClick={() => setForgotPassword(true)}>Forgot password?</button>
        </form>
        )}
        </>
      )}
      <a className="portal-return" href="/">Return to shop</a>
    </section>
  );
}
