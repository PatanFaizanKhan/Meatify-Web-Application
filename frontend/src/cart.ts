import type { Product } from "./types";

export interface CartLine {
  product: Product;
  quantity: number;
}

const STORAGE_KEY = "meatify-cart-v1";

export function readCart(): CartLine[] {
  if (!sessionStorage.getItem("meatify-access-token")) {
    localStorage.removeItem(STORAGE_KEY);
    return [];
  }
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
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

export function saveCart(lines: CartLine[]): void {
  if (!sessionStorage.getItem("meatify-access-token")) {
    localStorage.removeItem(STORAGE_KEY);
    return;
  }
  localStorage.setItem(STORAGE_KEY, JSON.stringify(lines));
}

export function cartCount(lines: CartLine[]): number {
  return lines.reduce((sum, line) => sum + line.quantity, 0);
}

export function cartSubtotalPaise(lines: CartLine[]): number {
  return lines.reduce((sum, line) => sum + line.product.price_paise * line.quantity, 0);
}
