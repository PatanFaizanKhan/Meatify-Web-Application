import { useEffect, useState } from "react";
import { isAxiosError } from "axios";
import { Eye, EyeOff } from "lucide-react";
import { loginCustomer, registerCustomer, requestCustomerPasswordReset } from "./api";
import type { AuthSession } from "./types";

interface Props {
  onAuthenticated: (session: AuthSession) => void | Promise<void>;
}

const PASSWORD_RULE_MESSAGE =
  "Password must be at least 8 characters and include an uppercase letter, a number, and a special character.";

function validatePassword(password: string): string | null {
  if (
    password.length < 8 ||
    !/[A-Z]/.test(password) ||
    !/[0-9]/.test(password) ||
    !/[^A-Za-z0-9]/.test(password)
  ) {
    return PASSWORD_RULE_MESSAGE;
  }
  return null;
}

function messageFromError(error: unknown): string {
  if (isAxiosError<{ detail?: string }>(error) && error.response?.data.detail) {
    return error.response.data.detail;
  }
  return "We couldn't complete that request. Please try again.";
}

export default function CustomerSignIn({ onAuthenticated }: Props) {
  const [creatingAccount, setCreatingAccount] = useState(false);
  const [requestingReset, setRequestingReset] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setFullName("");
    setEmail("");
    setPassword("");
    setShowPassword(false);
    setMessage("");
  }, []);

  async function submitCredentials(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const passwordError = creatingAccount ? validatePassword(password) : null;
    if (passwordError) {
      setMessage(passwordError);
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const session = creatingAccount
        ? await registerCustomer({ full_name: fullName, email, password })
        : await loginCustomer({ email, password });
      if (session.user.role !== "customer") {
        setMessage("Use the appropriate staff portal for this account.");
        return;
      }
      await onAuthenticated(session);
    } catch (error) {
      setMessage(messageFromError(error));
    } finally {
      setBusy(false);
    }
  }

  async function submitPasswordResetRequest(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const result = await requestCustomerPasswordReset(email);
      setMessage(result.message);
    } catch (error) {
      setMessage(messageFromError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="customer-sign-in">
      <div className="checkout-intro">
        <h3>{requestingReset ? "Reset your password" : creatingAccount ? "Create your account" : "Sign in to MEATIFY"}</h3>
        <p>{requestingReset ? "Enter your account email and we’ll send a one-time reset link." : creatingAccount ? "Create an account with your name and email address." : "Use your email and password to continue."}</p>
      </div>
      {requestingReset ? (
        <form onSubmit={submitPasswordResetRequest} autoComplete="off">
          <label>Email<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
          {message && <p className={message.startsWith("If an active") ? "portal-success" : "checkout-error"} role={message.startsWith("If an active") ? "status" : "alert"}>{message}</p>}
          <button className="primary-button checkout-button" disabled={busy}>{busy ? "Sending..." : "Send reset link"}</button>
        </form>
      ) : (
      <form onSubmit={submitCredentials} autoComplete="off">
        {creatingAccount && (
          <label>Full name<input autoComplete="name" value={fullName} onChange={(event) => setFullName(event.target.value)} minLength={2} maxLength={120} required /></label>
        )}
        <label>Email<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
        <label>
          Password
          <div className="password-input-wrap">
            <input
              type={showPassword ? "text" : "password"}
              autoComplete={creatingAccount ? "new-password" : "current-password"}
              minLength={creatingAccount ? 8 : undefined}
              maxLength={128}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
            <button
              type="button"
              className="password-toggle"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              aria-pressed={showPassword}
            >
              {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>
        </label>
        {creatingAccount && <p className="password-hint">At least 8 characters with 1 uppercase letter, 1 number, and 1 special character.</p>}
        {message && <p className="checkout-error" role="alert">{message}</p>}
        <button className="primary-button checkout-button" disabled={busy}>
          {busy ? "Please wait..." : creatingAccount ? "Create account" : "Sign in"}
        </button>
        {!creatingAccount && <button type="button" className="checkout-text-button" onClick={() => { setRequestingReset(true); setMessage(""); }}>Forgot password?</button>}
      </form>
      )}
      <button
        type="button"
        className="checkout-text-button"
        onClick={() => {
          if (requestingReset) {
            setRequestingReset(false);
            setMessage("");
            return;
          }
          setCreatingAccount((current) => !current);
          setFullName("");
          setEmail("");
          setPassword("");
          setShowPassword(false);
          setMessage("");
        }}
      >
        {requestingReset ? "Back to sign in" : creatingAccount ? "Already have an account? Sign in" : "New to MEATIFY? Create an account"}
      </button>
    </section>
  );
}
