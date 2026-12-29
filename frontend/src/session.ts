import type { AuthSession, User } from "./types";

const SESSION_KEY = "meatify-user";
export const SESSION_CHANGE_EVENT = "meatify-session-change";

function notifySessionChange(): void {
  window.dispatchEvent(new Event(SESSION_CHANGE_EVENT));
}

export function readStoredUser(): User | null {
  if (!sessionStorage.getItem("meatify-access-token")) return null;
  try {
    const value: unknown = JSON.parse(sessionStorage.getItem(SESSION_KEY) || "null");
    if (
      typeof value === "object" &&
      value !== null &&
      "id" in value &&
      typeof value.id === "number" &&
      "email" in value &&
      typeof value.email === "string" &&
      "full_name" in value &&
      typeof value.full_name === "string" &&
      "phone" in value &&
      (typeof value.phone === "string" || value.phone === null) &&
      "role" in value &&
      typeof value.role === "string"
    ) {
      return value as User;
    }
  } catch {
    sessionStorage.removeItem(SESSION_KEY);
  }
  sessionStorage.removeItem("meatify-access-token");
  sessionStorage.removeItem(SESSION_KEY);
  return null;
}

export function saveSession(session: AuthSession): void {
  sessionStorage.setItem("meatify-access-token", session.access_token);
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(session.user));
  notifySessionChange();
}

export function saveUser(user: User): void {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(user));
  notifySessionChange();
}

export function clearSession(): void {
  sessionStorage.removeItem("meatify-access-token");
  sessionStorage.removeItem(SESSION_KEY);
  localStorage.removeItem("meatify-cart-v1");
  localStorage.removeItem("meatify-guest-cart-v1");
  notifySessionChange();
}
