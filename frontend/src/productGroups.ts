import type { Product } from "./types";

export function groupProducts(products: Product[]): Product[][] {
  return Object.values(products.reduce<Record<string, Product[]>>((groups, product) => {
    const key = product.variation_group || product.slug;
    (groups[key] ??= []).push(product);
    return groups;
  }, {}));
}
