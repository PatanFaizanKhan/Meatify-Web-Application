import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import App from "./App";
import ProductDetailsPage from "./ProductDetailsPage";
import {
  checkServiceability,
  clearCart,
  fetchAddresses,
  fetchActiveOffers,
  fetchCategories,
  fetchCart,
  fetchProductDetail,
  fetchProductRecommendations,
  fetchProductReviews,
  addWishlistItem,
  fetchProducts,
  fetchSubcategories,
  loginCustomer,
  removeCartItem,
  removeWishlistItem,
  searchServiceAreas,
  setCartItem,
} from "./api";
import { clearSession, saveSession } from "./session";
import type { Category, Offer, Product, Serviceability } from "./types";

const chicken: Category = {
  id: 1,
  name: "Chicken",
  slug: "chicken",
  description: "",
  image_url: "/placeholders/chicken.svg",
  image_alt: "Chicken image placeholder",
  sort_order: 1,
  is_active: true,
};
const product: Product = {
  id: 1,
  name: "Chicken Curry Cut",
  slug: "chicken-curry-cut",
  description: "Fresh curry pieces",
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
  category: chicken,
};

vi.mock("./api", () => ({
  fetchAddresses: vi.fn(async () => []),
  fetchActiveOffers: vi.fn(async () => []),
  fetchCart: vi.fn(async () => []),
  fetchCategories: vi.fn(async () => [chicken]),
  fetchProductDetail: vi.fn(async () => ({ ...product, variations: [product] })),
  fetchProductRecommendations: vi.fn(async () => ({
    related_products: [],
    frequently_bought_together: [],
    popular_products: [],
  })),
  fetchProductReviews: vi.fn(async () => ({
    average_rating: null,
    review_count: 0,
    reviews: [],
  })),
  fetchWishlist: vi.fn(async () => []),
  addWishlistItem: vi.fn(async () => product),
  removeWishlistItem: vi.fn(async () => undefined),
  setCartItem: vi.fn(async () => undefined),
  removeCartItem: vi.fn(async () => undefined),
  clearCart: vi.fn(async () => undefined),
  fetchSubcategories: vi.fn(async () => [{
    id: 1,
    category_id: chicken.id,
    name: "Curry Cuts",
    slug: "curry-cuts",
    image_url: "/placeholders/chicken.svg",
    image_alt: "placeholder",
    sort_order: 1,
    is_active: true,
  }]),
  fetchProducts: vi.fn(async ({ q = "", sort = "featured" }: { q?: string; sort?: string }) => ({
    items: sort === "featured" && product.name.toLowerCase().includes(q.toLowerCase()) ? [product] : [],
    total: sort === "featured" && product.name.toLowerCase().includes(q.toLowerCase()) ? 1 : 0,
  })),
  loginCustomer: vi.fn(async () => ({
    access_token: "signed-in-token",
    token_type: "bearer",
    user: {
      id: 1,
      email: "customer@example.com",
      full_name: "Test Customer",
      phone: null,
      role: "customer",
    },
  })),
  checkServiceability: vi.fn(),
  searchServiceAreas: vi.fn(async () => [
    {
      pincode: "560038",
      serviceable: true,
      area: "Indiranagar",
      city: "Bengaluru",
      state: "Karnataka",
      delivery_fee_paise: 0,
      minimum_order_paise: 49900,
      free_delivery_threshold_paise: 50000,
      estimated_delivery_minutes: 90,
    },
  ]),
}));

function renderApp(initialPath = "/") {
  window.history.replaceState({}, "", initialPath);
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<App />} />
          <Route path="/products/:slug" element={<ProductDetailsPage />} />
          <Route path="*" element={<App />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>,
  );
}

describe("customer storefront", () => {
  it("renders footer links to real storefront sections and preserves staff portals", async () => {
    renderApp();

    expect(screen.getByRole("contentinfo")).toHaveAttribute("id", "footer");
    expect(screen.getByRole("link", { name: "About Us" })).toHaveAttribute("href", "/#about");
    expect(screen.getByRole("link", { name: "Our Story" })).toHaveAttribute("href", "/#story");
    expect(screen.getByRole("link", { name: "Our Promise" })).toHaveAttribute("href", "/#promise");
    expect(screen.getByRole("link", { name: "Why Choose Meatify?" })).toHaveAttribute("href", "/#why");
    expect(document.getElementById("about")).toBeInTheDocument();
    expect(document.getElementById("story")).toBeInTheDocument();
    expect(document.getElementById("promise")).toBeInTheDocument();
    expect(document.getElementById("why")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Admin portal" })).toHaveAttribute("href", "/admin");
    expect(screen.getByRole("link", { name: "Delivery portal" })).toHaveAttribute("href", "/delivery");
  });

  it("keeps the brand and shopping controls visible with intuitive navigation", async () => {
    renderApp();

    const brand = screen.getAllByRole("link", { name: "MEATIFY home" })[0];
    const headerInner = document.querySelector(".header-inner");
    const deliveryButton = screen.getByRole("button", { name: "Choose your area" });

    expect(headerInner).toContainElement(brand);
    expect(headerInner).toContainElement(deliveryButton);
    expect(headerInner).toContainElement(screen.getByRole("navigation", { name: "Main navigation" }));
    expect(headerInner).toContainElement(screen.getByRole("button", { name: "Open cart, 0 items" }));
    expect(screen.getByText(/FRESH CUTS · THOUGHTFULLY SOURCED/)).toBeInTheDocument();
  });

  it("shows three accessible hero banners and lets shoppers browse from a slide", async () => {
    vi.mocked(fetchCategories).mockResolvedValueOnce([
      chicken,
      { ...chicken, id: 2, name: "Mutton", slug: "mutton" },
      { ...chicken, id: 3, name: "Fish & Seafood", slug: "seafood" },
      { ...chicken, id: 4, name: "Eggs", slug: "eggs" },
    ]);
    Object.defineProperty(Element.prototype, "scrollIntoView", {
      configurable: true,
      value: vi.fn(),
    });
    renderApp();

    const slides = [...document.querySelectorAll(".hero-slide")];
    expect(slides).toHaveLength(3);
    expect(screen.getByRole("region", { name: "Featured fresh cuts" })).toHaveAttribute(
      "aria-roledescription",
      "carousel",
    );
    fireEvent.click(screen.getByRole("button", { name: "Next featured cut" }));
    expect(slides[1]).toHaveClass("active");
    fireEvent.click(screen.getByRole("button", { name: "Shop now" }));
    expect(screen.getByRole("link", { name: "Mutton" })).toHaveClass("active");
  });

  it("renders current offers from the live offer API", async () => {
    const offer: Offer = {
      code: "FRESH10",
      description: "Save on your next fresh order",
      discount_type: "percentage",
      discount_value: 10,
      max_discount_paise: 5000,
      minimum_order_paise: 49900,
      expires_at: "2027-01-31T00:00:00Z",
    };
    vi.mocked(fetchActiveOffers).mockResolvedValueOnce([offer]);

    renderApp();

    expect(await screen.findByRole("heading", { name: "Today's special offers" })).toBeInTheDocument();
    expect(screen.getByText("FRESH10")).toBeInTheDocument();
    expect(screen.getByText("10% off")).toBeInTheDocument();
    expect(screen.getByText(/Save up to ₹50/)).toBeInTheDocument();
  });

  it("renders bestseller products only from the sales-ranked catalog", async () => {
    vi.mocked(fetchProducts).mockImplementation(async ({ sort = "featured", q = "" }) => {
      if (sort === "bestselling") return { items: [product], total: 1 };
      if (sort === "popular") return { items: [], total: 0 };
      const matches = product.name.toLowerCase().includes(q.toLowerCase());
      return { items: matches ? [product] : [], total: matches ? 1 : 0 };
    });

    renderApp();

    expect(await screen.findByRole("heading", { name: "Bestselling products" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "View details for Chicken Curry Cut" }).length).toBeGreaterThan(0);
    expect(vi.mocked(fetchProducts).mock.calls.some(([params]) => params.sort === "bestselling")).toBe(true);
    expect(screen.queryByText("BESTSELLER")).not.toBeInTheDocument();
  });

  it("applies price, stock, and sort controls to the catalogue request", async () => {
    renderApp();

    fireEvent.change(screen.getByLabelText("Minimum price in rupees"), { target: { value: "12.50" } });
    fireEvent.change(screen.getByLabelText("Maximum price in rupees"), { target: { value: "300" } });
    fireEvent.click(screen.getByLabelText("In stock only"));
    fireEvent.change(screen.getByRole("combobox", { name: "Sort products" }), {
      target: { value: "price-asc" },
    });

    await waitFor(() => {
      expect(vi.mocked(fetchProducts).mock.calls.some(([params]) =>
        params.min_price_paise === 1250
        && params.max_price_paise === 30000
        && params.in_stock === true
        && params.sort === "price-asc",
      )).toBe(true);
    });
  });

  it("opens a standalone product page with quantity, related products, and basket integration", async () => {
    const relatedProduct: Product = {
      ...product,
      id: 2,
      name: "Chicken Breast Boneless",
      slug: "chicken-breast-boneless",
      image_url: "/product-images/chicken-breast.jpg",
      variation_group: "chicken-breast",
    };
    vi.mocked(fetchProducts).mockImplementation(async (params) => {
      if (params.sort === "bestselling" || params.sort === "popular") {
        return { items: [], total: 0 };
      }
      return { items: [product, relatedProduct], total: 2 };
    });
    renderApp();

    fireEvent.click(await screen.findByRole("button", { name: "View details for Chicken Curry Cut" }));
    expect(await screen.findByRole("heading", { name: "Chicken Curry Cut" })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/products/chicken-curry-cut");
    expect(await screen.findByRole("heading", { name: "You may also like" })).toBeInTheDocument();
    expect(screen.getByText("Chicken Breast Boneless", { selector: ".related-product strong" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Increase quantity of Chicken Curry Cut" }));
    fireEvent.click(screen.getByRole("button", { name: "Increase quantity of Chicken Curry Cut" }));
    expect(screen.getByText("3", { selector: "output" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Add to basket" }));

    expect(await screen.findByText("3 × Chicken Curry Cut added to your basket.", { selector: ".product-page-success" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: "View basket, 3 items" }));
    expect(await screen.findByRole("button", { name: "Open cart, 3 items" })).toBeInTheDocument();
  });

  it("limits product detail additions to the remaining available stock", async () => {
    localStorage.setItem("meatify-cart-v1", JSON.stringify([{ product, quantity: 9 }]));
    renderApp();

    fireEvent.click(await screen.findByRole("button", { name: "View details for Chicken Curry Cut" }));
    const addButton = await screen.findByRole("button", { name: "Add to basket" });
    expect(addButton).toBeEnabled();
    expect(screen.getByRole("button", { name: "Increase quantity of Chicken Curry Cut" })).toBeDisabled();

    fireEvent.click(addButton);

    expect(await screen.findByText("1 × Chicken Curry Cut added to your basket.", { selector: ".product-page-success" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Stock limit reached" })).toBeDisabled();
    expect(JSON.parse(localStorage.getItem("meatify-cart-v1") || "[]")[0].quantity).toBe(10);
  });

  it("asks the customer to check the delivery area again after a page reload", async () => {
    localStorage.setItem("meatify-pincode", "560038");
    localStorage.setItem("meatify-area", "Indiranagar");
    renderApp();

    expect(screen.getByText("Choose area")).toBeInTheDocument();
    await waitFor(() => {
      expect(localStorage.getItem("meatify-pincode")).toBeNull();
      expect(localStorage.getItem("meatify-area")).toBeNull();
    });

    fireEvent.click(screen.getByRole("button", { name: "Choose your area" }));
    expect(screen.getByRole("textbox", { name: "Area name or 6-digit PIN code" })).toHaveValue("");
  });

  beforeEach(() => {
    saveSession({
      access_token: "test-token",
      token_type: "bearer",
      user: {
        id: 1,
        email: "customer@example.com",
        full_name: "Test Customer",
        phone: null,
        role: "customer",
      },
    });
    vi.mocked(fetchCart).mockResolvedValue([]);
    vi.mocked(fetchCategories).mockResolvedValue([chicken]);
    vi.mocked(fetchSubcategories).mockResolvedValue([{
      id: 1,
      category_id: chicken.id,
      name: "Curry Cuts",
      slug: "curry-cuts",
      image_url: "/placeholders/chicken.svg",
      image_alt: "placeholder",
      sort_order: 1,
      is_active: true,
    }]);
    vi.mocked(fetchProducts).mockImplementation(async ({ q = "", sort = "featured" }) => {
      const matches = sort === "featured" && product.name.toLowerCase().includes(q.toLowerCase());
      return {
        items: matches ? [product] : [],
        total: matches ? 1 : 0,
      };
    });
  });

  afterEach(() => {
    cleanup();
    Reflect.deleteProperty(Element.prototype, "scrollIntoView");
    localStorage.clear();
    clearSession();
  });

  it("loads products and filters the catalog through search", async () => {
    renderApp();
    expect(await screen.findByText("Chicken Curry Cut")).toBeInTheDocument();

    fireEvent.change(screen.getByRole("textbox", { name: "Search products" }), {
      target: { value: "not available" },
    });
    expect(await screen.findByText("No cuts found")).toBeInTheDocument();
  });

  it("keeps a guest basket and preserves it when signing in at checkout", async () => {
    clearSession();
    localStorage.setItem("meatify-wishlist-v1", JSON.stringify([product.slug]));
    renderApp();

    await screen.findByText("Chicken Curry Cut");
    fireEvent.click(screen.getByRole("button", { name: "Add Chicken Curry Cut to basket" }));

    expect(await screen.findByRole("dialog", { name: /My basket \(1\)/ })).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem("meatify-guest-cart-v1") || "[]")).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "Checkout" }));
    expect(await screen.findByRole("heading", { name: "Sign in to MEATIFY" })).toBeInTheDocument();
    vi.mocked(fetchCart).mockResolvedValue([
      { product_id: product.id, slug: product.slug, quantity: 2 },
    ]);
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "+919876543210" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Correct1!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Delivery details")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Open cart, 3 items" })).toBeInTheDocument();
      expect(JSON.parse(localStorage.getItem("meatify-cart-v1") || "[]")[0].quantity).toBe(3);
      expect(localStorage.getItem("meatify-guest-cart-v1")).toBeNull();
      expect(addWishlistItem).toHaveBeenCalledWith(product.id);
    });
    expect(setCartItem).toHaveBeenCalledWith(product.id, 3);
    expect(fetchAddresses).toHaveBeenCalled();
    expect(fetchCart).toHaveBeenCalled();
    expect(loginCustomer).toHaveBeenCalledWith({
      phone: "+919876543210",
      password: "Correct1!",
    });
  });

  it("opens the database-backed Chicken Liver subcategory and adds its product to the basket", async () => {
    const liverProduct: Product = {
      ...product,
      id: 8,
      name: "Chicken Liver",
      slug: "chicken-liver",
      description: "Fresh, cleaned chicken liver.",
      image_url: "/product-images/chicken-livers.jpg",
      subcategory: "Liver",
      variation_group: "chicken-liver",
      price_paise: 22900,
      available_quantity: 25,
    };
    const liverSubcategory = {
      id: 8,
      category_id: chicken.id,
      name: "Liver",
      slug: "liver",
      image_url: "/product-images/chicken-livers.jpg",
      image_alt: "Fresh raw chicken livers",
      sort_order: 4,
      is_active: true,
    };
    vi.mocked(fetchSubcategories).mockImplementation(async (category) =>
      category === "chicken" ? [liverSubcategory] : [],
    );
    vi.mocked(fetchProducts).mockImplementation(async ({ subcategory }) =>
      subcategory === "Liver"
        ? { items: [liverProduct], total: 1 }
        : { items: [product], total: 1 },
    );

    Object.defineProperty(Element.prototype, "scrollIntoView", {
      configurable: true,
      value: vi.fn(),
    });
    renderApp();
    const chickenButtons = await screen.findAllByRole("button", { name: "Chicken" });
    fireEvent.click(chickenButtons[chickenButtons.length - 1]);
    fireEvent.click(await screen.findByRole("button", { name: /Liver/ }));

    expect(await screen.findByText("Chicken Liver")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Fresh raw chicken livers in a bowl with garnish" })).toHaveAttribute(
      "src",
      "/product-images/chicken-livers.jpg",
    );
    fireEvent.click(screen.getByRole("button", { name: "Add Chicken Liver to basket" }));

    expect(await screen.findByRole("dialog", { name: /My basket/ })).toBeInTheDocument();
    expect(screen.getAllByText("Chicken Liver").length).toBeGreaterThan(1);
  });

  it("uses the product SKU photo when one is configured", async () => {
    vi.mocked(fetchProducts).mockResolvedValueOnce({
      items: [{
        ...product,
        image_url: "/product-images/chicken-pieces.jpg",
      }],
      total: 1,
    });

    renderApp();
    const image = await screen.findByRole("img", { name: "Chicken Curry Cut" });
    expect(image).toHaveAttribute("src", "/product-images/chicken-pieces.jpg");
  });

  it("shows a product discount only when a configured compare-at price is higher", async () => {
    const discounted = { ...product, compare_at_price_paise: 32000 };
    vi.mocked(fetchProducts).mockImplementation(async ({ sort = "featured" }) =>
      sort === "featured" ? { items: [discounted], total: 1 } : { items: [], total: 0 },
    );

    renderApp();

    expect(await screen.findByText("10% off")).toBeInTheDocument();
    expect(screen.getByText("₹320", { selector: "del" })).toBeInTheDocument();
  });

  it("uses a real category photo when the API category image is a placeholder", async () => {
    renderApp();

    const image = await screen.findByRole("img", { name: "Fresh whole chicken with drumsticks" });
    expect(image).toHaveAttribute("src", "/product-images/chicken-category.jpg");
  });

  it("uses the supplied Mutton Boneless photo with an accurate image description", async () => {
    const muttonProduct: Product = {
      ...product,
      name: "Mutton Boneless Cubes",
      image_url: "/product-images/mutton-boneless.jpg",
      category: { ...chicken, id: 2, name: "Mutton", slug: "mutton" },
    };
    vi.mocked(fetchProducts).mockResolvedValueOnce({ items: [muttonProduct], total: 1 });

    renderApp();

    const image = await screen.findByRole("img", { name: "Fresh raw boneless mutton cubes" });
    expect(image).toHaveAttribute("src", "/product-images/mutton-boneless.jpg");
  });

  it("shows all four supplied category photos on the customer dashboard", async () => {
    vi.mocked(fetchCategories).mockResolvedValueOnce([
      chicken,
      { ...chicken, id: 2, name: "Mutton", slug: "mutton" },
      { ...chicken, id: 3, name: "Fish & Seafood", slug: "seafood" },
      { ...chicken, id: 4, name: "Eggs", slug: "eggs" },
    ]);

    renderApp();

    for (const [alt, src] of [
      ["Fresh whole chicken with drumsticks", "/product-images/chicken-category.jpg"],
      ["Fresh raw mutton cuts", "/product-images/mutton-category.jpg"],
      ["Fresh whole fish on ice with lemon and herbs", "/product-images/fish-category.jpg"],
      ["Fresh white eggs in a woven basket", "/product-images/eggs-category.jpg"],
    ]) {
      expect(await screen.findByRole("img", { name: alt })).toHaveAttribute("src", src);
    }
  });

  it("removes the duplicate hero category buttons while keeping category cards", async () => {
    renderApp();

    expect(await screen.findByRole("button", { name: /Explore Chicken/ })).toBeInTheDocument();
    expect(document.querySelector(".hero-specialties")).toBeNull();
  });

  it("shows the requested egg subcategory names without changing API filter values", async () => {
    vi.mocked(fetchCategories).mockResolvedValueOnce([
      { ...chicken, id: 4, name: "Eggs", slug: "eggs" },
    ]);
    vi.mocked(fetchSubcategories).mockImplementation(async (category) =>
      category === "eggs"
        ? [
            { id: 1, category_id: 4, name: "Farm Fresh Classic Eggs", slug: "farm-fresh-classic-eggs", image_url: "/product-images/classic-eggs-bowl.jpg", image_alt: "Classic egg photo", sort_order: 1, is_active: true },
            { id: 2, category_id: 4, name: "Country Eggs", slug: "country-eggs", image_url: "/product-images/country-eggs-nest.jpg", image_alt: "Nati egg photo", sort_order: 2, is_active: true },
            { id: 3, category_id: 4, name: "Brown Eggs", slug: "brown-eggs", image_url: "/product-images/brown-eggs.jpg", image_alt: "Brown egg photo", sort_order: 3, is_active: true },
          ]
        : [],
    );

    Object.defineProperty(Element.prototype, "scrollIntoView", {
      configurable: true,
      value: vi.fn(),
    });
    renderApp();
    fireEvent.click(await screen.findByRole("button", { name: /Explore Eggs/ }));

    expect(await screen.findByRole("button", { name: /Classic Eggs/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Nati Eggs/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Brown Eggs/ })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Nati Eggs" })).toHaveValue("Country Eggs");
  });

  it("falls back to the local category photo when a configured image fails to load", async () => {
    vi.mocked(fetchCategories).mockResolvedValueOnce([{
      ...chicken,
      image_url: "https://invalid.example/chicken.jpg",
      image_alt: "Chicken category photo",
    }]);

    renderApp();
    const image = await screen.findByRole("img", { name: "Chicken category photo" });
    expect(image).toHaveAttribute("src", "https://invalid.example/chicken.jpg");
    fireEvent.error(image);
    expect(image).toHaveAttribute("src", "/product-images/chicken-category.jpg");
  });

  it("does not substitute a different cut photo when the SKU image is missing", async () => {
    vi.mocked(fetchProducts).mockResolvedValueOnce({
      items: [{
        ...product,
        subcategory_image_url: "/product-images/chicken-drumsticks.jpg",
        subcategory_image_alt: "Raw chicken drumsticks",
      }],
      total: 1,
    });

    renderApp();
    const image = await screen.findByRole("img", { name: "Chicken Curry Cut" });
    expect(image).toHaveAttribute("src", "/placeholders/chicken.svg");
    expect(image).not.toHaveAttribute("src", "/product-images/chicken-drumsticks.jpg");
  });

  it("adds a product to the saved basket and changes its quantity", async () => {
    renderApp();
    await screen.findByText("Chicken Curry Cut");
    fireEvent.click(screen.getByRole("button", { name: "Add Chicken Curry Cut to basket" }));

    expect(await screen.findByRole("dialog", { name: /My basket/ })).toBeInTheDocument();
    expect(screen.getAllByText("₹289")).not.toHaveLength(0);
    expect(JSON.parse(localStorage.getItem("meatify-cart-v1") || "[]")[0].quantity).toBe(1);

    fireEvent.click(screen.getByRole("button", { name: "Add one Chicken Curry Cut" }));
    await waitFor(() => {
      expect(JSON.parse(localStorage.getItem("meatify-cart-v1") || "[]")[0].quantity).toBe(2);
    });
  });

  it("persists favorite changes to the authenticated wishlist", async () => {
    vi.mocked(addWishlistItem).mockClear();
    vi.mocked(removeWishlistItem).mockClear();
    renderApp();
    await screen.findByText("Chicken Curry Cut");

    fireEvent.click(screen.getByRole("button", { name: "Add Chicken Curry Cut to wishlist" }));
    await waitFor(() => expect(addWishlistItem).toHaveBeenCalledWith(product.id));
    expect(screen.getByRole("button", { name: "Remove Chicken Curry Cut from wishlist" })).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(screen.getByRole("button", { name: "Remove Chicken Curry Cut from wishlist" }));
    await waitFor(() => expect(removeWishlistItem).toHaveBeenCalledWith(product.id));
  });

  it("shows approved feedback, purchase-based recommendations, and recently viewed products", async () => {
    const recentlyViewedProduct = {
      ...product,
      id: 3,
      name: "Chicken Drumsticks",
      slug: "chicken-drumsticks",
    };
    vi.mocked(fetchProductDetail).mockImplementation(async (slug) => {
      const viewed = slug === recentlyViewedProduct.slug ? recentlyViewedProduct : product;
      return { ...viewed, variations: [viewed] };
    });
    vi.mocked(fetchProductRecommendations).mockResolvedValue({
      related_products: [],
      frequently_bought_together: [recentlyViewedProduct],
      popular_products: [],
    });
    vi.mocked(fetchProductReviews).mockResolvedValue({
      average_rating: 5,
      review_count: 1,
      reviews: [{
        id: 4,
        rating: 5,
        body: "Fresh and well packed.",
        created_at: "2026-12-29T10:00:00Z",
        reviewer: "Verified customer",
      }],
    });
    localStorage.setItem("meatify-recently-viewed-v1", JSON.stringify(["chicken-drumsticks"]));

    renderApp("/products/chicken-curry-cut");

    expect(await screen.findByRole("heading", { name: "Chicken Curry Cut" })).toBeInTheDocument();
    expect(await screen.findByText("Fresh and well packed.")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Frequently bought together" })).toBeInTheDocument();
    expect(await screen.findByRole("region", { name: "Recently viewed" })).toHaveTextContent("Chicken Drumsticks");
    expect(JSON.parse(localStorage.getItem("meatify-recently-viewed-v1") || "[]")[0]).toBe(product.slug);
  });

  it("removes a basket line and clears the authenticated basket", async () => {
    renderApp();
    await screen.findByText("Chicken Curry Cut");
    fireEvent.click(screen.getByRole("button", { name: "Add Chicken Curry Cut to basket" }));
    expect(await screen.findByRole("dialog", { name: /My basket/ })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(await screen.findByText("Your basket is waiting.")).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem("meatify-cart-v1") || "[]")).toEqual([]);
    expect(removeCartItem).toHaveBeenCalledWith(product.id);

    fireEvent.click(screen.getByRole("button", { name: "Close basket" }));
    fireEvent.click(screen.getByRole("button", { name: "Add Chicken Curry Cut to basket" }));
    expect(await screen.findByRole("button", { name: "Clear basket" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear basket" }));

    await waitFor(() => expect(clearCart).toHaveBeenCalledOnce());
    expect(await screen.findByText("Your basket is waiting.")).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem("meatify-cart-v1") || "[]")).toEqual([]);
  });

  it("adds the selected size as its own cart SKU", async () => {
    vi.mocked(fetchProducts).mockResolvedValueOnce({
      items: [
        product,
        {
          ...product,
          id: 2,
          slug: "chicken-curry-cut-1kg",
          price_paise: 52000,
          unit_label: "1 kg",
        },
      ],
      total: 2,
    });
    renderApp();
    const size = await screen.findByRole("combobox", { name: "Cut or pack size for Chicken Curry Cut" });
    fireEvent.change(size, { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: "Add Chicken Curry Cut to basket" }));

    expect(JSON.parse(localStorage.getItem("meatify-cart-v1") || "[]")[0].product.id).toBe(2);
    expect(JSON.parse(localStorage.getItem("meatify-cart-v1") || "[]")[0].product.unit_label).toBe("1 kg");
  });

  it("recalculates the delivery quote as the basket subtotal changes", async () => {
    vi.mocked(checkServiceability).mockImplementation(async (pincode, subtotal) => ({
      pincode,
      serviceable: true,
      area: "Indiranagar",
      delivery_fee_paise: (subtotal ?? 0) >= 50000 ? 0 : 2500,
      minimum_order_paise: 25000,
      free_delivery_threshold_paise: 50000,
      estimated_delivery_minutes: 90,
    } satisfies Serviceability));

    renderApp();
    await screen.findByText("Chicken Curry Cut");
    fireEvent.click(screen.getByRole("button", { name: "Choose your area" }));
    fireEvent.change(screen.getByRole("textbox", { name: "Area name or 6-digit PIN code" }), {
      target: { value: "Indiranagar" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Check area/i }));
    expect(await screen.findByText(/Good news — we deliver to Indiranagar \(560038\)/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Add Chicken Curry Cut to basket" }));

    expect(await screen.findByText(/Add ₹211 more for free delivery/)).toBeInTheDocument();
    expect(checkServiceability).toHaveBeenCalledWith("560038", 28900);

    fireEvent.click(screen.getByRole("button", { name: "Add one Chicken Curry Cut" }));
    expect(await screen.findByText("Free delivery applied.")).toBeInTheDocument();
    await waitFor(() => expect(checkServiceability).toHaveBeenCalledWith("560038", 57800));
  });

  it("opens delivery-area selection and allows choosing by area name or seeing current location option", async () => {
    renderApp();
    fireEvent.click(screen.getByRole("button", { name: /Choose your area/ }));

    expect(await screen.findByRole("dialog", { name: "Where should we deliver?" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Use current location/i })).toBeInTheDocument();

    const input = screen.getByRole("textbox", { name: "Area name or 6-digit PIN code" });
    fireEvent.change(input, { target: { value: "Indiranagar" } });
    fireEvent.click(screen.getByRole("button", { name: /Check area/i }));

    expect(await screen.findByText(/Good news — we deliver to Indiranagar \(560038\)/)).toBeInTheDocument();
    expect(searchServiceAreas).toHaveBeenCalled();
  });

  it("shows Login in the top bar when signed out and My account when signed in", async () => {
    clearSession();
    renderApp();
    const loginLink = screen.getByRole("link", { name: "Login to your account" });
    expect(loginLink).toHaveTextContent("Login");
    expect(loginLink).toHaveAttribute("href", "/login");

    saveSession({
      access_token: "test-token",
      token_type: "bearer",
      user: {
        id: 1,
        email: "customer@example.com",
        full_name: "Test Customer",
        phone: null,
        role: "customer",
      },
    });

    await waitFor(() => {
      expect(screen.getByRole("link", { name: "My account and orders" })).toHaveTextContent("My account");
    });
  });
});
