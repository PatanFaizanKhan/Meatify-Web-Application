import { beforeEach, describe, expect, it } from "vitest";
import { cartCount, cartSubtotalPaise, readCart, saveCart, type CartLine } from "./cart";

const lines: CartLine[] = [{
  product: {
    id: 1,
    name: "Chicken Curry Cut",
    slug: "chicken-curry-cut",
    description: "Fresh cut",
    image_url: "",
    subcategory_id: null,
    subcategory_image_url: "",
    subcategory_image_alt: "",
    subcategory: "Curry Cuts",
    variation_group: "chicken-curry-cut",
    price_paise: 28900,
    unit_label: "500 g",
    available_quantity: 10,
    is_active: true,
    sort_order: 1,
    images: [],
    category: {
      id: 1, name: "Chicken", slug: "chicken", description: "",
      image_url: "", image_alt: "", sort_order: 1, is_active: true,
    },
  },
  quantity: 2,
}];

describe("browser cart", () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    sessionStorage.setItem("meatify-access-token", "test-token");
  });

  it("calculates quantities and subtotal in paise", () => {
    expect(cartCount(lines)).toBe(2);
    expect(cartSubtotalPaise(lines)).toBe(57800);
  });

  it("persists and restores cart lines", () => {
    saveCart(lines);
    expect(readCart()).toEqual(lines);
  });

  it("deduplicates stored product lines and caps their combined quantity", () => {
    saveCart([
      ...lines,
      { ...lines[0], quantity: 49 },
    ]);

    expect(readCart()).toHaveLength(1);
    expect(readCart()[0].quantity).toBe(50);
  });

  it("persists a guest basket without an access token", () => {
    sessionStorage.removeItem("meatify-access-token");

    saveCart(lines);

    expect(readCart()).toEqual(lines);
    expect(localStorage.getItem("meatify-guest-cart-v1")).not.toBeNull();
  });

  it("recovers safely from malformed local storage", () => {
    localStorage.setItem("meatify-cart-v1", "{");
    expect(readCart()).toEqual([]);
  });
});
