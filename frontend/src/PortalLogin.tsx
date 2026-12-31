import { useState } from "react";
import { isAxiosError } from "axios";
import { changeCustomerPassword, loginPortal, requestCustomerPasswordReset } from "./api";
import { Eye, EyeOff } from "lucide-react";
import { saveSession } from "./session";
import type { AuthSession, User } from "./types";

interface Props {
  title: string;
  expectedRole: "admin" | "delivery";
  onAuthenticated: (user: User) => void;
  allowEmailPasswordReset?: boolean;
}

function getRequestErrorMessage(error: unknown, fallback: string): string {
  if (!isAxiosError(error)) return fallback;

  const responseData: unknown = error.response?.data;
  if (responseData && typeof responseData === "object" && "detail" in responseData) {
    const detail: unknown = responseData.detail;
    if (typeof detail === "string" && detail.trim()) return detail;
    if (Array.isArray(detail)) {
      const messages = detail.flatMap((item: unknown) =>
        item && typeof item === "object" && "msg" in item && typeof item.msg === "string"
          ? [item.msg]
          : [],
      );
      if (messages.length) return messages.join("; ");
    }
  }

  if (error.response) return `${fallback} (HTTP ${error.response.status}).`;
  return fallback;
}

export default function PortalLogin({
  title,
  expectedRole,
  onAuthenticated,
  allowEmailPasswordReset = true,
}: Props) {
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [temporarySession, setTemporarySession] = useState<AuthSession | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [forgotPassword, setForgotPassword] = useState(false);
  const [resetMessage, setResetMessage] = useState("");
  const [resetError, setResetError] = useState("");

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const session = await loginPortal(expectedRole, { phone: phone.trim(), password });
      if (session.user.role !== expectedRole) {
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
      setMessage(getRequestErrorMessage(
        error,
        "Sign-in failed. Could not reach the Meatify API; check your connection and CORS configuration.",
      ));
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
      }, temporarySession.access_token);
      saveSession(session);
      onAuthenticated(session.user);
    } catch (error) {
      setMessage(getRequestErrorMessage(
        error,
        "Password change failed. Check your connection and try again.",
      ));
    } finally {
      setBusy(false);
    }
  }

  async function submitPasswordResetRequest(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setResetMessage("");
    setResetError("");
    try {
      const result = await requestCustomerPasswordReset(email);
      setResetMessage(result.message);
    } catch (error) {
      setResetError(getRequestErrorMessage(
        error,
        "Password reset could not be requested. Check your connection and try again.",
      ));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="portal-login">
      <span className="eyebrow">MEATIFY SECURE ACCESS</span>
      <h1>{temporarySession ? "Set a new password" : title}</h1>
      <p>{temporarySession ? "Choose a new password before using this portal." : "Sign in with your registered phone number and password."}</p>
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
          <section className="portal-empty">
            <h2>Password reset</h2>
            <p>Enter the email address registered to your account and we’ll send a one-time password reset link.</p>
            <form onSubmit={submitPasswordResetRequest}>
              <label>Email<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
              {resetMessage && <p className="portal-success" role="status">{resetMessage}</p>}
              {resetError && <p className="portal-error" role="alert">{resetError}</p>}
              <button className="primary-button" disabled={busy}>{busy ? "Sending..." : "Send reset link"}</button>
            </form>
            <button type="button" className="outline-button" onClick={() => { setForgotPassword(false); setResetMessage(""); setResetError(""); }}>Back to sign in</button>
          </section>
        ) : (
        <form onSubmit={submit}>
          <label>Phone number<input type="tel" autoComplete="username" value={phone} onChange={(event) => setPhone(event.target.value)} pattern="\+?[0-9]{10,15}" title="Enter 10 to 15 digits, optionally starting with +" required /></label>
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
          {allowEmailPasswordReset && <button type="button" className="portal-forgot" onClick={() => setForgotPassword(true)}>Forgot password?</button>}
        </form>
        )}
        </>
      )}
      <a className="portal-return" href="/">Return to shop</a>
    </section>
  );
}
