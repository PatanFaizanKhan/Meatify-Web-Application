import type { Product } from "./types";

const PRODUCT_PLACEHOLDERS: Record<string, string> = {
  chicken: "/placeholders/chicken.svg",
  mutton: "/placeholders/mutton.svg",
  seafood: "/placeholders/seafood.svg",
  eggs: "/placeholders/eggs.svg",
};

const PRODUCT_IMAGE_ALT_TEXTS: Record<string, string> = {
  "/product-images/chicken-curry-cut-platter.jpg": "Fresh raw bone-in chicken curry cuts on a platter",
  "/product-images/chicken-livers.jpg": "Fresh raw chicken livers in a bowl with garnish",
  "/product-images/chicken-keema.jpg": "Fresh ground chicken in a bowl",
  "/product-images/chicken-boneless-cubes.jpg": "Fresh boneless chicken cubes with parsley garnish",
  "/product-images/chicken-breast.jpg": "Fresh raw boneless chicken breast fillets",
  "/product-images/chicken-lollipop.jpg": "Fresh raw chicken lollipop cuts arranged on a plate",
  "/product-images/chicken-mince.jpg": "Raw mince; species not verified by the photo source",
  "/product-images/mutton-boneless.jpg": "Fresh raw boneless mutton cubes",
  "/product-images/mutton-liver.jpg": "Raw liver at a butcher display; species not verified by the photo source",
  "/product-images/mutton-mince.jpg": "Raw ground meat; species not verified by the photo source",
  "/product-images/mutton-chops.jpg": "Fresh raw lamb chops",
  "/product-images/rohu-steaks.jpg": "Raw fish steaks; species not verified by the photo source",
  "/product-images/seer-fish-steaks.jpg": "Raw fish steaks; species not verified by the photo source",
  "/product-images/pomfret-curry-cut.jpg": "Raw silver pomfret slices; illustrative curry-cut photo",
};

export function productPlaceholderFor(categorySlug: string): string {
  return PRODUCT_PLACEHOLDERS[categorySlug] ?? "/product-placeholder.svg";
}

export function productImageFor(product: Product): string {
  return product.image_url || product.images[0]?.image_url || productPlaceholderFor(product.category.slug);
}

export function productImageAltFor(product: Product): string {
  const imageUrl = product.image_url || product.images[0]?.image_url;
  const galleryAlt = product.images.find((image) => image.image_url === imageUrl)?.alt_text;
  return galleryAlt || (imageUrl && PRODUCT_IMAGE_ALT_TEXTS[imageUrl]) || product.name;
}
