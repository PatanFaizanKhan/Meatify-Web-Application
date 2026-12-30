import type { Product } from "./types";

export interface CartLine {
  product: Product;
  quantity: number;
}

const AUTH_STORAGE_KEY = "meatify-cart-v1";
const GUEST_STORAGE_KEY = "meatify-guest-cart-v1";

function isCartLine(value: unknown): value is CartLine {
  if (typeof value !== "object" || value === null) return false;
  const line = value as { product?: unknown; quantity?: unknown };
  if (typeof line.product !== "object" || line.product === null) return false;

  const product = line.product as Partial<Product>;
  return Number.isInteger(product.id)
    && (product.id ?? 0) > 0
    && typeof product.name === "string"
    && typeof product.slug === "string"
    && typeof product.image_url === "string"
    && Number.isInteger(product.price_paise)
    && (product.price_paise ?? -1) >= 0
    && typeof product.unit_label === "string"
    && Number.isInteger(product.available_quantity)
    && typeof product.is_active === "boolean"
    && Array.isArray(product.images)
    && typeof product.category?.slug === "string"
    && typeof line.quantity === "number"
    && Number.isInteger(line.quantity)
    && line.quantity > 0
    && line.quantity <= 50;
}

export function normalizeCartLines(lines: unknown): CartLine[] {
  if (!Array.isArray(lines)) return [];
  const normalized = new Map<number, CartLine>();
  for (const candidate of lines) {
    if (!isCartLine(candidate)) continue;
    const existing = normalized.get(candidate.product.id);
    normalized.set(candidate.product.id, {
      product: candidate.product,
      quantity: Math.min(50, (existing?.quantity ?? 0) + candidate.quantity),
    });
  }
  return [...normalized.values()];
}

function readStoredCart(storageKey: string): CartLine[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(storageKey) || "[]");
    return normalizeCartLines(saved);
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
  localStorage.setItem(storageKey, JSON.stringify(normalizeCartLines(lines)));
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
