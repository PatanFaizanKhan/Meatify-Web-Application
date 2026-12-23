const CATEGORY_PHOTOS: Record<string, { url: string; alt: string }> = {
  chicken: {
    url: "/product-images/chicken-breast.jpg",
    alt: "Raw chicken breast",
  },
  mutton: {
    url: "/product-images/goat-curry.jpg",
    alt: "Goat curry; representative mutton category photo",
  },
  seafood: {
    url: "/product-images/pomfret.png",
    alt: "Fresh pomfret fish",
  },
  eggs: {
    url: "/product-images/white-eggs.jpg",
    alt: "White eggs in a carton",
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
