const CATEGORY_PHOTOS: Record<string, { url: string; alt: string }> = {
  chicken: {
    url: "/product-images/chicken-category.jpg",
    alt: "Fresh whole chicken with drumsticks",
  },
  mutton: {
    url: "/product-images/mutton-category.jpg",
    alt: "Fresh raw mutton cuts",
  },
  seafood: {
    url: "/product-images/fish-category.jpg",
    alt: "Fresh whole fish on ice with lemon and herbs",
  },
  eggs: {
    url: "/product-images/eggs-category.jpg",
    alt: "Fresh white eggs in a woven basket",
  },
};

export const categoryImageFor = (slug: string) =>
  CATEGORY_PHOTOS[slug]?.url ?? "/product-placeholder.svg";

export const categoryImageUrlFor = (slug: string, imageUrl: string) =>
  !imageUrl || imageUrl.startsWith("/placeholders/")
    ? categoryImageFor(slug)
    : imageUrl;

export const categoryImageAltFor = (slug: string, imageAlt: string, imageUrl: string) =>
  !imageUrl || imageUrl.startsWith("/placeholders/")
    ? CATEGORY_PHOTOS[slug]?.alt ?? `${slug} category image`
    : imageAlt || `${slug} category image`;
