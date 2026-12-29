import type { Product } from "./types";

export interface CartLine {
  product: Product;
  quantity: number;
}

const AUTH_STORAGE_KEY = "meatify-cart-v1";
const GUEST_STORAGE_KEY = "meatify-guest-cart-v1";

function readStoredCart(storageKey: string): CartLine[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(storageKey) || "[]");
    if (!Array.isArray(saved)) return [];
    return saved.filter(
      (line): line is CartLine =>
        typeof line === "object" &&
        line !== null &&
        "product" in line &&
        "quantity" in line &&
        typeof line.quantity === "number" &&
        line.quantity > 0,
    );
  } catch {
    return [];
  }
}

export function readCart(): CartLine[] {
  const storageKey = sessionStorage.getItem("meatify-access-token")
    ? AUTH_STORAGE_KEY
    : GUEST_STORAGE_KEY;
  return readStoredCart(storageKey);
}

export function readGuestCart(): CartLine[] {
  return readStoredCart(GUEST_STORAGE_KEY);
}

export function saveCart(lines: CartLine[]): void {
  const storageKey = sessionStorage.getItem("meatify-access-token")
    ? AUTH_STORAGE_KEY
    : GUEST_STORAGE_KEY;
  localStorage.setItem(storageKey, JSON.stringify(lines));
}

export function clearGuestCart(): void {
  localStorage.removeItem(GUEST_STORAGE_KEY);
}

export function cartCount(lines: CartLine[]): number {
  return lines.reduce((sum, line) => sum + line.quantity, 0);
}

export function cartSubtotalPaise(lines: CartLine[]): number {
  return lines.reduce((sum, line) => sum + line.product.price_paise * line.quantity, 0);
}
