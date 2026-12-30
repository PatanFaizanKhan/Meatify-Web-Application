import { useEffect, useState } from "react";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { useLocation, useNavigate } from "react-router-dom";
import CheckoutPanel from "./CheckoutPanel";
import DeliveryQuote from "./DeliveryQuote";
import SiteFooter from "./SiteFooter";
import {
  ArrowDown,
  ArrowRight,
  Award,
  Check,
  ChefHat,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock,
  Drumstick,
  Egg,
  Fish,
  Heart,
  Leaf,
  LocateFixed,
  MapPin,
  Menu,
  Minus,
  Pause,
  Play,
  Plus,
  Search,
  ShieldCheck,
  ShoppingBag,
  Snowflake,
  Trash2,
  UserRound,
  X,
} from "lucide-react";
import { addWishlistItem, checkServiceability, clearCart as clearServerCart, fetchActiveOffers, fetchCart, fetchCategories, fetchProductDetail, fetchProducts, fetchSubcategories, fetchWishlist, removeCartItem, removeWishlistItem, searchServiceAreas, setCartItem } from "./api";
import { cartCount, cartSubtotalPaise, clearGuestCart, normalizeCartLines, readCart, readGuestCart, saveCart, type CartLine } from "./cart";
import { categoryImageAltFor, categoryImageFor, categoryImageUrlFor } from "./categoryImages";
import { productImageAltFor, productImageFor, productPlaceholderFor } from "./productMedia";
import { groupProducts } from "./productGroups";
import { productDiscountPercent } from "./productPricing";
import { readStoredUser, SESSION_CHANGE_EVENT } from "./session";
import type { Offer, Product, Subcategory, User } from "./types";

const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(paise / 100);

const SUBCATEGORY_LABELS: Record<string, Record<string, string>> = {
  mutton: {
    "Mutton Curry Cuts": "Mutton Curry Cut",
    "Boneless Mutton": "Mutton Boneless",
  },
  eggs: {
    "Farm Fresh Classic Eggs": "Classic Eggs",
    "Country Eggs": "Nati Eggs",
  },
};
const subcategoryLabelFor = (categorySlug: string, name: string) =>
  SUBCATEGORY_LABELS[categorySlug]?.[name] ?? name;

function readLocalWishlist(): string[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem("meatify-wishlist-v1") || "[]");
    return Array.isArray(saved)
      ? [...new Set(saved.filter((item): item is string => typeof item === "string"))]
      : [];
  } catch {
    return [];
  }
}

interface ProductShelfProps {
  id: string;
  eyebrow: string;
  title: string;
  description: string;
  products: Product[];
  isError: boolean;
  onSelect: (product: Product) => void;
  onAdd: (product: Product) => void;
}

function ProductShelf({
  id,
  eyebrow,
  title,
  description,
  products,
  isError,
  onSelect,
  onAdd,
}: ProductShelfProps) {
  const groups = groupProducts(products).slice(0, 4);
  if (!isError && groups.length === 0) return null;

  return (
    <section className="home-shelf" aria-labelledby={`${id}-title`}>
      <div className="home-shelf-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-line" /> {eyebrow}</div>
          <h2 id={`${id}-title`}>{title}</h2>
          <p>{description}</p>
        </div>
        <a className="text-link" href="#shop">Explore the shop <ArrowRight size={16} /></a>
      </div>
      {isError ? (
        <p className="inline-error" role="alert">{title} couldn't load. Please try again later.</p>
      ) : (
        <div className="home-shelf-grid">
          {groups.map((variations) => {
            const product = variations.find((item) => item.available_quantity > 0) ?? variations[0];
            const discountPercent = productDiscountPercent(product.price_paise, product.compare_at_price_paise);
            return (
              <article className="shelf-product-card" key={variations[0].variation_group || product.slug}>
                <button
                  type="button"
                  className="shelf-product-image"
                  onClick={() => onSelect(product)}
                  aria-label={`View details for ${product.name}`}
                >
                  <img
                    src={productImageFor(product)}
                    alt={productImageAltFor(product)}
                    loading="lazy"
                    decoding="async"
                    onError={(event) => {
                      event.currentTarget.src = productPlaceholderFor(product.category.slug);
                    }}
                  />
                </button>
                <div className="shelf-product-copy">
                  <span>{product.category.name}</span>
                  <h3><button type="button" onClick={() => onSelect(product)}>{product.name}</button></h3>
                  <p className="shelf-product-price">
                    <strong>{money(product.price_paise)}</strong> <small>/ {product.unit_label}</small>
                    {discountPercent !== null && <><del>{money(product.compare_at_price_paise ?? 0)}</del><b className="product-discount-inline">{discountPercent}% off</b></>}
                  </p>
                  <button
                    type="button"
                    className="shelf-add-button"
                    disabled={product.available_quantity === 0}
                    onClick={() => onAdd(product)}
                    aria-label={`Add ${product.name} to basket`}
                  >
                    {product.available_quantity === 0 ? "Out of stock" : "Add to basket"}
                    {product.available_quantity > 0 && <Plus size={15} />}
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

function offerHeadline(offer: Offer): string {
  return offer.discount_type === "percentage"
    ? `${offer.discount_value}% off`
    : `${money(offer.discount_value)} off`;
}

const SPECIALTY_PILLARS = [
  {
    slug: "chicken",
    title: "Chicken",
    subtitle: "Antibiotic-residue free · Skinless & bone-in cuts",
    cuts: "Curry Cut · Breast · Drumsticks · Lollipop · Keema",
    Icon: Drumstick,
  },
  {
    slug: "mutton",
    title: "Mutton",
    subtitle: "Pasture-raised goat · Rich, tender & evenly trimmed",
    cuts: "Curry Cut · Boneless Cubes · Fresh Keema",
    Icon: ChefHat,
  },
  {
    slug: "seafood",
    title: "Fish & Seafood",
    subtitle: "Daily coastal & river catch · Zero ammonia or glaze",
    cuts: "Rohu Steaks · Cleaned Prawns · Surmai · Pomfret",
    Icon: Fish,
  },
  {
    slug: "eggs",
    title: "Eggs",
    subtitle: "Nest-laid daily · Naturally nutritious & clean",
    cuts: "Farm White · Country Desi · Free-Range Brown",
    Icon: Egg,
  },
] as const;

function App() {
  const location = useLocation();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [subcategory, setSubcategory] = useState("");
  const [sort, setSort] = useState<"featured" | "price-asc" | "price-desc" | "name">("featured");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [cart, setCart] = useState<CartLine[]>(readCart);
  const [cartSyncMessage, setCartSyncMessage] = useState("");
  const [cartActionBusy, setCartActionBusy] = useState(false);
  const [wishlistSyncMessage, setWishlistSyncMessage] = useState("");
  const [liked, setLiked] = useState<string[]>(readLocalWishlist);
  const [selectedVariations, setSelectedVariations] = useState<Record<string, number>>({});
  const [cartOpen, setCartOpen] = useState(false);
  const [checkoutOpen, setCheckoutOpen] = useState(false);
  const [locationOpen, setLocationOpen] = useState(false);
  const [pincode, setPincode] = useState("");
  const [areaName, setAreaName] = useState("");
  const [pinInput, setPinInput] = useState("");
  const [locationMessage, setLocationMessage] = useState("");
  const [checkingPin, setCheckingPin] = useState(false);
  const [detectingLocation, setDetectingLocation] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [user, setUser] = useState<User | null>(readStoredUser);
  const [heroSlide, setHeroSlide] = useState(0);
  const [heroPaused, setHeroPaused] = useState(false);
  const heroSlides = [
    {
      image: "/product-images/hero-chicken.jpg",
      alt: "Fresh chicken cuts ready for cooking",
      eyebrow: "FRESHLY PREPPED, DAILY",
      title: "Chicken, cut your way.",
      subtitle: "Curry cuts, boneless and more—ready for the meals you love.",
      category: "chicken",
    },
    {
      image: "/product-images/hero-mutton.jpg",
      alt: "Fresh mutton cuts arranged in a bowl",
      eyebrow: "A LITTLE EXTRA CARE",
      title: "Make room for mutton.",
      subtitle: "Carefully trimmed cuts for slow-cooked favourites and weekend feasts.",
      category: "mutton",
    },
    {
      image: "/product-images/hero-seafood.jpg",
      alt: "Fresh seafood laid out for preparation",
      eyebrow: "FRESH FROM THE COAST",
      title: "Bring home the catch.",
      subtitle: "Fresh seafood, prepared with care for easy, delicious cooking.",
      category: "seafood",
    },
  ];

  useEffect(() => {
    const syncUser = () => {
      const nextUser = readStoredUser();
      setUser(nextUser);
      if (!nextUser) {
        setCart(readCart());
        return;
      }
      if (nextUser.role === "customer") {
        const localSlugs = readLocalWishlist();
        void fetchWishlist()
          .then(async (serverProducts) => {
            const resolvedLocal = await Promise.all(localSlugs.map(async (slug) => {
              try {
                return await fetchProductDetail(slug);
              } catch {
                return null;
              }
            }));
            const localProducts = resolvedLocal
              .filter((detail): detail is NonNullable<typeof detail> => detail !== null)
              .map((detail) => detail.variations[0] ?? detail);
            const serverIds = new Set(serverProducts.map((product) => product.id));
            await Promise.all(localProducts
              .filter((product) => !serverIds.has(product.id))
              .map((product) => addWishlistItem(product.id)));
            setLiked([...new Set([
              ...serverProducts.map((product) => product.slug),
              ...localProducts.map((product) => product.slug),
            ])]);
            setWishlistSyncMessage("");
          })
          .catch(() => {
            setWishlistSyncMessage("Your saved favourites remain on this device, but account sync failed.");
          });
      }
      const localCart = readCart();
      const guestCart = readGuestCart();
      void fetchCart()
        .then(async (items) => {
          const lines = await Promise.all(items.map(async (item) => {
            try {
              const detail = await fetchProductDetail(item.slug);
              const product = detail.variations.find((variation) => variation.id === item.product_id) ?? detail;
              return { product, quantity: item.quantity };
            } catch {
              return null;
            }
          }));
          const merged = new Map<number, CartLine>();
          for (const line of lines) {
            if (line) merged.set(line.product.id, line);
          }
          for (const line of localCart) {
            const existing = merged.get(line.product.id);
            if (existing) {
              existing.quantity = Math.max(existing.quantity, line.quantity);
            } else {
              merged.set(line.product.id, line);
            }
          }
          for (const line of guestCart) {
            const existing = merged.get(line.product.id);
            if (existing) existing.quantity += line.quantity;
            else merged.set(line.product.id, line);
          }
          const nextCart = normalizeCartLines([...merged.values()]);
          setCart(nextCart);
          saveCart(nextCart);
          clearGuestCart();
          await Promise.all(nextCart.map((line) => setCartItem(line.product.id, line.quantity)));
          setCartSyncMessage("");
        })
        .catch(() => {
          const merged = new Map<number, CartLine>();
          for (const line of [...localCart, ...guestCart]) {
            const existing = merged.get(line.product.id);
            if (existing) existing.quantity += line.quantity;
            else merged.set(line.product.id, line);
          }
          const nextCart = normalizeCartLines([...merged.values()]);
          setCart(nextCart);
          saveCart(nextCart);
          clearGuestCart();
          setCartSyncMessage("Your basket is saved on this device, but account sync failed. Please try again before checkout.");
        });
    };
    window.addEventListener(SESSION_CHANGE_EVENT, syncUser);
    window.addEventListener("storage", syncUser);
    syncUser();
    return () => {
      window.removeEventListener(SESSION_CHANGE_EVENT, syncUser);
      window.removeEventListener("storage", syncUser);
    };
  }, []);

  useEffect(() => {
    localStorage.setItem("meatify-wishlist-v1", JSON.stringify(liked));
  }, [liked]);

  useEffect(() => {
    localStorage.removeItem("meatify-pincode");
    localStorage.removeItem("meatify-area");
  }, []);

  useEffect(() => {
    if (location.pathname === "/" && new URLSearchParams(location.search).get("basket") === "open") {
      setCartOpen(true);
      navigate("/", { replace: true });
    }
  }, [location.pathname, location.search, navigate]);

  useEffect(() => {
    if (heroPaused || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    const timer = window.setInterval(() => {
      setHeroSlide((current) => (current + 1) % heroSlides.length);
    }, 5500);
    return () => window.clearInterval(timer);
  }, [heroPaused, heroSlides.length]);

  const categoriesQuery = useQuery({ queryKey: ["categories"], queryFn: fetchCategories });
  const subcategoriesQuery = useQuery({
    queryKey: ["subcategories", category],
    queryFn: () => fetchSubcategories(category || undefined),
  });
  const productsQuery = useInfiniteQuery({
    queryKey: ["products", query, category, subcategory, sort, minPrice, maxPrice, inStockOnly],
    initialPageParam: 0,
    queryFn: ({ pageParam }) => fetchProducts({
      q: query || undefined,
      category: category || undefined,
      subcategory: subcategory || undefined,
      sort,
      min_price_paise: minPrice ? Math.round(Number(minPrice) * 100) : undefined,
      max_price_paise: maxPrice ? Math.round(Number(maxPrice) * 100) : undefined,
      in_stock: inStockOnly,
      limit: 100,
      offset: pageParam,
    }),
    getNextPageParam: (lastPage, pages) =>
      pages.reduce((count, page) => count + page.items.length, 0) < lastPage.total
        ? pages.reduce((count, page) => count + page.items.length, 0)
        : undefined,
  });
  const bestsellersQuery = useQuery({
    queryKey: ["homepage-products", "bestselling"],
    queryFn: () => fetchProducts({ sort: "bestselling", in_stock: true, limit: 8 }),
    staleTime: 60_000,
  });
  const popularQuery = useQuery({
    queryKey: ["homepage-products", "popular"],
    queryFn: () => fetchProducts({ sort: "popular", in_stock: true, limit: 8 }),
    staleTime: 60_000,
  });
  const offersQuery = useQuery({
    queryKey: ["homepage-offers"],
    queryFn: fetchActiveOffers,
    staleTime: 60_000,
  });
  const products = productsQuery.data?.pages.flatMap((page) => page.items) ?? [];
  const productTotal = productsQuery.data?.pages[0]?.total ?? 0;
  const productGroups = groupProducts(products);
  const count = cartCount(cart);
  const subtotal = cartSubtotalPaise(cart);
  const areasQuery = useQuery({
    queryKey: ["service-areas", pinInput, subtotal],
    queryFn: () => searchServiceAreas(pinInput, subtotal),
    enabled: locationOpen,
  });
  function selectCategoryAndScroll(slug: string) {
    setCategory(slug);
    setSubcategory("");
    setMobileMenuOpen(false);
    document.getElementById("shop")?.scrollIntoView({ behavior: "smooth" });
  }

  function showProductDetail(product: Product) {
    navigate(`/products/${encodeURIComponent(product.slug)}`);
  }

  function updateCart(next: CartLine[]) {
    const normalized = normalizeCartLines(next);
    setCart(normalized);
    saveCart(normalized);
  }

  function toggleWishlist(product: Product) {
    const wasLiked = liked.includes(product.slug);
    setLiked((current) => wasLiked
      ? current.filter((slug) => slug !== product.slug)
      : [...current, product.slug]);
    setWishlistSyncMessage("");
    if (readStoredUser()?.role !== "customer") return;
    const request = wasLiked
      ? removeWishlistItem(product.id)
      : addWishlistItem(product.id);
    void request.catch(() => {
      setWishlistSyncMessage("Your favourites changed on this device, but account sync failed.");
    });
  }

  function addToCart(product: Product, quantityToAdd = 1) {
    const found = cart.find((line) => line.product.id === product.id);
    const maximum = Math.min(50, product.available_quantity);
    if (maximum <= (found?.quantity ?? 0)) return;
    const next = found
      ? cart.map((line) =>
          line.product.id === product.id
            ? { ...line, quantity: Math.min(maximum, line.quantity + quantityToAdd) }
            : line,
        )
      : [...cart, { product, quantity: Math.min(maximum, quantityToAdd) }];
    updateCart(next);
    const quantity = next.find((line) => line.product.id === product.id)?.quantity ?? 1;
    if (readStoredUser()) {
      void setCartItem(product.id, quantity).catch(() => {
        setCartSyncMessage("Your basket is saved on this device, but account sync failed. Please try again before checkout.");
      });
    }
    setCheckoutOpen(false);
    setCartOpen(true);
  }

  function changeQuantity(productId: number, difference: number) {
    const line = cart.find((item) => item.product.id === productId);
    if (!line) return;
    const maximum = Math.min(50, line.product.available_quantity);
    if (difference > 0 && line.quantity >= maximum) return;
    const next = cart
      .map((line) =>
        line.product.id === productId
          ? {
              ...line,
              quantity: difference > 0
                ? Math.min(maximum, line.quantity + difference)
                : Math.max(0, line.quantity + difference),
            }
          : line,
      )
      .filter((line) => line.quantity > 0);
    updateCart(next);
    if (readStoredUser()) {
      const nextQuantity = next.find((line) => line.product.id === productId)?.quantity;
      if (nextQuantity) {
        void setCartItem(productId, nextQuantity).catch(() => {
          setCartSyncMessage("Your basket is saved on this device, but account sync failed. Please try again before checkout.");
        });
      } else {
        void removeCartItem(productId).catch(() => {
          setCartSyncMessage("Your basket is saved on this device, but account sync failed. Please try again before checkout.");
        });
      }
    }
  }

  function removeCartLine(productId: number) {
    updateCart(cart.filter((line) => line.product.id !== productId));
    if (readStoredUser()) {
      void removeCartItem(productId).catch(() => {
        setCartSyncMessage("The item was removed on this device, but account basket sync failed. Refresh your basket before checkout.");
      });
    }
  }

  async function clearBasket() {
    setCartActionBusy(true);
    setCartSyncMessage("");
    try {
      if (readStoredUser()) await clearServerCart();
      updateCart([]);
    } catch {
      setCartSyncMessage("We couldn't clear your account basket. Please try again.");
    } finally {
      setCartActionBusy(false);
    }
  }

  function applyServiceableArea(result: {
    pincode: string;
    area?: string | null;
    delivery_fee_paise?: number | null;
    minimum_order_paise?: number | null;
  }) {
    const resolvedArea = result.area?.trim() || "Bengaluru";
    setPincode(result.pincode);
    setAreaName(resolvedArea);
    setPinInput(result.pincode);
    const quoteMessage = result.delivery_fee_paise === 0
      ? " Your delivery is free."
      : ` Delivery is ${money(result.delivery_fee_paise ?? 0)}.`;
    setLocationMessage(`Good news — we deliver to ${resolvedArea} (${result.pincode}).${quoteMessage}`);
  }

  async function submitPincode(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = pinInput.trim();
    if (!trimmed) return;
    setCheckingPin(true);
    setLocationMessage("");
    try {
      if (/^[0-9]{6}$/.test(trimmed)) {
        const result = await checkServiceability(trimmed, subtotal);
        if (result.serviceable) {
          applyServiceableArea(result);
        } else {
          setLocationMessage("We currently deliver across Bangalore (PIN codes 560001–560110).");
        }
      } else {
        const matches = await searchServiceAreas(trimmed, subtotal);
        if (matches.length > 0) {
          applyServiceableArea(matches[0]);
        } else {
          setLocationMessage("No matching Bangalore area found. Try another neighbourhood name or a 6-digit PIN code.");
        }
      }
    } catch (error) {
      setLocationMessage(
        isAxiosError(error) && error.response?.status === 422
          ? "Please enter a valid Bangalore area name or 6-digit PIN code."
          : "We couldn't check delivery right now. Please try again.",
      );
    } finally {
      setCheckingPin(false);
    }
  }

  function detectCurrentLocation() {
    if (!navigator.geolocation) {
      setLocationMessage("Location detection is not supported in this browser. Please enter your area name or PIN code.");
      return;
    }
    setDetectingLocation(true);
    setLocationMessage("");
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        try {
          const response = await fetch(
            `https://nominatim.openstreetmap.org/reverse?format=json&lat=${coords.latitude}&lon=${coords.longitude}&zoom=18&addressdetails=1`,
          );
          if (!response.ok) throw new Error("Reverse geocode failed");
          const data = (await response.json()) as {
            address?: {
              postcode?: string;
              suburb?: string;
              neighbourhood?: string;
              city_district?: string;
            };
          };
          const postcode = (data.address?.postcode || "").replace(/\D/g, "").slice(0, 6);
          if (postcode.length === 6) {
            const result = await checkServiceability(postcode, subtotal);
            if (result.serviceable) {
              applyServiceableArea({
                ...result,
                area: result.area || data.address?.suburb || data.address?.neighbourhood || "Bengaluru",
              });
              return;
            }
          }
          const areaHint = data.address?.suburb || data.address?.neighbourhood || data.address?.city_district;
          if (areaHint) {
            const matches = await searchServiceAreas(areaHint, subtotal);
            if (matches.length > 0) {
              applyServiceableArea(matches[0]);
              return;
            }
          }
          setLocationMessage("We detected your coordinates, but couldn't match a Bangalore PIN code. Please select your area below.");
        } catch {
          setLocationMessage("Couldn't resolve your current area automatically. Please choose your Bangalore area or enter a PIN code.");
        } finally {
          setDetectingLocation(false);
        }
      },
      () => {
        setDetectingLocation(false);
        setLocationMessage("Location permission was denied. Please search by area name or enter your 6-digit PIN code.");
      },
      { timeout: 10000 },
    );
  }

  return (
    <div className="min-h-screen bg-cream text-ink">
      <div className="announcement">
        <div className="announcement-center">
          <span className="announcement-message">FRESH CUTS · THOUGHTFULLY SOURCED · DELIVERED ACROSS BENGALURU</span>
        </div>
      </div>
      <header className="site-header">
        <div className="header-inner">
          <a className="brand header-brand" href="/" aria-label="MEATIFY home">
            <img className="brand-logo" src="/meatify-logo.svg" alt="" />
            <span className="brand-word">MEATIFY<span className="brand-period">.</span><small>FRESHNESS, DELIVERED</small></span>
          </a>
          <button
            className="header-location"
            onClick={() => { setPinInput(pincode); setLocationOpen(true); setLocationMessage(""); }}
            aria-label="Choose your area"
          >
            <MapPin size={15} />
            <span><small>DELIVERING TO</small><strong>{areaName ? `${areaName} (${pincode})` : "Choose area"}</strong></span>
            <ChevronDown size={13} />
          </button>
          <button className="mobile-menu icon-button" aria-label={mobileMenuOpen ? "Close menu" : "Open menu"} aria-expanded={mobileMenuOpen} onClick={() => setMobileMenuOpen(!mobileMenuOpen)}>
            {mobileMenuOpen ? <X size={21} /> : <Menu size={21} />}
          </button>
          <nav className={`main-nav ${mobileMenuOpen ? "nav-open" : ""}`} aria-label="Main navigation">
            <a className={category === "chicken" ? "active" : ""} href="#shop" onClick={() => selectCategoryAndScroll("chicken")}>Chicken</a>
            <a className={category === "mutton" ? "active" : ""} href="#shop" onClick={() => selectCategoryAndScroll("mutton")}>Mutton</a>
            <a className={category === "seafood" ? "active" : ""} href="#shop" onClick={() => selectCategoryAndScroll("seafood")}>Seafood</a>
            <a className={category === "eggs" ? "active" : ""} href="#shop" onClick={() => selectCategoryAndScroll("eggs")}>Eggs</a>
            <a href="#promise" onClick={() => setMobileMenuOpen(false)}>Our promise</a>
          </nav>
          <div className="header-actions">
            <a
              className="account-button"
              href={user ? "/account" : "/login"}
              aria-label={user ? "My account and orders" : "Login to your account"}
            >
              <UserRound size={18} /><span>{user ? "My account" : "Login"}</span>
            </a>
            <button className="cart-button" onClick={() => { setCheckoutOpen(false); setCartOpen(true); }} aria-label={`Open cart, ${count} items`}>
              <ShoppingBag size={19} /><span className="cart-label">My basket</span><b>{count}</b>
            </button>
          </div>
        </div>
      </header>

      <main>
        {wishlistSyncMessage && <p className="portal-error wishlist-sync-message" role="status">{wishlistSyncMessage}</p>}
        <section className="hero">
          <div className="hero-content">
            <div className="eyebrow"><span className="eyebrow-line" /> CHICKEN · MUTTON · SEAFOOD · EGGS</div>
            <h1>Four fresh specialties.<br /><em>Zero compromises.</em></h1>
            <p>Exclusively fresh Chicken, Mutton, Fish & Seafood, and Eggs — cut to order after you order and delivered across Bangalore.</p>
            <a className="primary-button" href="#shop">Shop fresh cuts <ArrowRight size={17} /></a>
            <div className="hero-note"><Check size={14} /><span>100% chemical-free, net-weight cuts — never frozen.</span></div>
          </div>
          <div
            className="hero-art hero-slideshow"
            role="region"
            aria-roledescription="carousel"
            aria-label="Featured fresh cuts"
          >
            {heroSlides.map((slide, index) => (
              <article
                key={slide.category}
                className={`hero-slide ${index === heroSlide ? "active" : ""}`}
                aria-hidden={index !== heroSlide}
                aria-roledescription="slide"
                aria-label={`${index + 1} of ${heroSlides.length}: ${slide.title}`}
              >
                <img
                  className="hero-slide-image"
                  src={slide.image}
                  alt={slide.alt}
                  loading={index === 0 ? "eager" : "lazy"}
                  decoding="async"
                />
                <div className="hero-slide-copy">
                  <span>{slide.eyebrow}</span>
                  <h2>{slide.title}</h2>
                  <p>{slide.subtitle}</p>
                  <button
                    type="button"
                    tabIndex={index === heroSlide ? 0 : -1}
                    onClick={() => selectCategoryAndScroll(slide.category)}
                  >
                    Shop now <ArrowRight size={15} />
                  </button>
                </div>
              </article>
            ))}
            <button className="hero-arrow hero-arrow-left" type="button" aria-label="Previous featured cut" onClick={() => setHeroSlide((heroSlide - 1 + heroSlides.length) % heroSlides.length)}><ChevronLeft size={20} /></button>
            <button className="hero-arrow hero-arrow-right" type="button" aria-label="Next featured cut" onClick={() => setHeroSlide((heroSlide + 1) % heroSlides.length)}><ChevronRight size={20} /></button>
            <button
              type="button"
              className="hero-pause"
              aria-label={heroPaused ? "Play featured slides" : "Pause featured slides"}
              onClick={() => setHeroPaused((current) => !current)}
            >
              {heroPaused ? <Play size={15} /> : <Pause size={15} />}
            </button>
            <div className="hero-dots" role="group" aria-label="Choose featured cut">
              {heroSlides.map((slide, index) => (
                <button
                  key={slide.category}
                  type="button"
                  className={index === heroSlide ? "active" : ""}
                  aria-label={`Show ${slide.title}`}
                  aria-current={index === heroSlide ? "true" : undefined}
                  onClick={() => setHeroSlide(index)}
                />
              ))}
            </div>
          </div>
          <div className="hero-side-label">ONLY CHICKEN, MUTTON, SEAFOOD & EGGS — BANGALORE</div>
        </section>

        <section className="trust-strip" id="promise">
          <div><ShieldCheck /><span><strong>100% chemical-free</strong><small>No ammonia, chlorine, or antibiotics</small></span></div>
          <div><Snowflake /><span><strong>Fresh and safely chilled</strong><small>Carefully packed for every delivery</small></span></div>
          <div><Award /><span><strong>Net weight promise</strong><small>Pay only for cleaned, ready cuts</small></span></div>
          <div><Clock /><span><strong>90-min Bangalore delivery</strong><small>Cut fresh after you place your order</small></span></div>
        </section>

        <section className="category-spotlight" id="categories" aria-label="Shop by category">
          <div className="spotlight-head">
            <div>
              <div className="eyebrow"><span className="eyebrow-line" /> OUR FOUR SPECIALTIES</div>
              <h2>Focused on what <em>matters.</em></h2>
            </div>
            <p>Unlike mega-grocers, we curate only four fresh categories every morning—so every cut is traceable and peak-fresh.</p>
          </div>
          <div className="spotlight-grid">
            {(categoriesQuery.data ?? []).map((item) => {
              const pillar = SPECIALTY_PILLARS.find((candidate) => candidate.slug === item.slug);
              const Icon = pillar?.Icon ?? Fish;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`spotlight-card ${category === item.slug ? "active" : ""}`}
                  onClick={() => selectCategoryAndScroll(item.slug)}
                >
                  <img
                    className="category-card-image"
                    src={categoryImageUrlFor(item.slug, item.image_url)}
                    alt={categoryImageAltFor(item.slug, item.image_alt, item.image_url)}
                    loading="lazy"
                    onError={(event) => {
                      const fallback = categoryImageFor(item.slug);
                      if (event.currentTarget.getAttribute("src") !== fallback) {
                        event.currentTarget.src = fallback;
                      }
                    }}
                  />
                  {categoryImageFor(item.slug) === "/product-placeholder.svg" &&
                    (item.image_alt.toLowerCase().includes("needs approval") || item.image_url.includes("/placeholders/")) && (
                    <small className="image-approval-note">Approved photo needed</small>
                  )}
                  <span className="spotlight-icon"><Icon size={19} /></span>
                  <strong>{item.name}</strong>
                  <span>{pillar?.subtitle ?? item.description}</span>
                  <small>{pillar?.cuts ?? "Fresh products and varieties"}</small>
                  <span className="spotlight-cta">Explore {item.name} <ArrowRight size={13} /></span>
                </button>
              );
            })}
          </div>
        </section>

        {offersQuery.isError && (
          <p className="offer-load-error" role="alert">Today's offers couldn't load. Please try again later.</p>
        )}
        {offersQuery.data && offersQuery.data.length > 0 && (
          <section className="offer-section" aria-labelledby="offers-title">
            <div className="offer-section-heading">
              <div>
                <div className="eyebrow"><span className="eyebrow-line" /> A LITTLE SOMETHING EXTRA</div>
                <h2 id="offers-title">Today's special offers</h2>
              </div>
              <span>Use your code at checkout</span>
            </div>
            <div className="offer-grid">
              {offersQuery.data.map((offer) => (
                <article className="offer-card" key={offer.code}>
                  <div className="offer-card-value">{offerHeadline(offer)}</div>
                  <div className="offer-card-copy">
                    <strong>{offer.description || "A little something extra on your next order."}</strong>
                    <span>Code <b>{offer.code}</b></span>
                    <small>
                      {offer.minimum_order_paise > 0
                        ? `On orders over ${money(offer.minimum_order_paise)}`
                        : "No minimum order"}
                      {offer.discount_type === "percentage" && offer.max_discount_paise !== null
                        ? ` · Save up to ${money(offer.max_discount_paise)}`
                        : ""}
                    </small>
                  </div>
                  <a href="#shop" aria-label={`Shop and use offer code ${offer.code}`}>Shop now <ArrowRight size={15} /></a>
                </article>
              ))}
            </div>
          </section>
        )}

        <ProductShelf
          id="bestsellers"
          eyebrow="CUSTOMER FAVOURITES"
          title="Bestselling products"
          description="The cuts customers come back for, ranked by delivered orders."
          products={bestsellersQuery.data?.items ?? []}
          isError={bestsellersQuery.isError}
          onSelect={showProductDetail}
          onAdd={addToCart}
        />

        <section className="shop-section" id="shop">
          <div className="section-heading">
            <div>
              <div className="eyebrow"><span className="eyebrow-line" /> FRESH PICKS, READY TO COOK</div>
              <h2>Find your next <em>favourite.</em></h2>
              <p>Carefully prepared cuts, ready for whatever's cooking.</p>
            </div>
            <a className="text-link" href="#shop" onClick={() => { setCategory(""); setQuery(""); }}>Explore all cuts <ArrowRight size={16} /></a>
          </div>

          <div className="shop-controls">
            <div className="category-tabs" aria-label="Filter by category">
              <button className={!category ? "active" : ""} onClick={() => { setCategory(""); setSubcategory(""); }}>All cuts</button>
              {categoriesQuery.data?.map((item) => (
                <button key={item.id} className={category === item.slug ? "active" : ""} onClick={() => { setCategory(item.slug); setSubcategory(""); }}>{item.name}</button>
              ))}
            </div>
            <label className="subcategory-filter">Subcategory
              <select aria-label="Filter by subcategory" value={subcategory} onChange={(event) => setSubcategory(event.target.value)}>
                <option value="">All</option>
                {(subcategoriesQuery.data ?? []).map((item: Subcategory) => <option key={item.id} value={item.name}>{subcategoryLabelFor(category, item.name)}</option>)}
              </select>
            </label>
            <label className="search-box">
              <Search size={17} />
              <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search fresh cuts" aria-label="Search products" />
              {query && <button aria-label="Clear search" onClick={() => setQuery("")}><X size={15} /></button>}
            </label>
          </div>
          <div className="catalog-filters" aria-label="Filter and sort products">
            <label>Min price (₹)
              <input
                type="text"
                inputMode="decimal"
                aria-label="Minimum price in rupees"
                value={minPrice}
                onChange={(event) => {
                  const value = event.currentTarget.value;
                  if (value === "" || (value !== "." && /^\d*\.?\d{0,2}$/.test(value))) setMinPrice(value);
                }}
              />
            </label>
            <label>Max price (₹)
              <input
                type="text"
                inputMode="decimal"
                aria-label="Maximum price in rupees"
                value={maxPrice}
                onChange={(event) => {
                  const value = event.currentTarget.value;
                  if (value === "" || (value !== "." && /^\d*\.?\d{0,2}$/.test(value))) setMaxPrice(value);
                }}
              />
            </label>
            <label className="in-stock-filter">
              <input type="checkbox" checked={inStockOnly} onChange={(event) => setInStockOnly(event.currentTarget.checked)} />
              In stock only
            </label>
            <label className="sort-filter">Sort by
              <select aria-label="Sort products" value={sort} onChange={(event) => {
                const value = event.currentTarget.value;
                if (
                  value === "featured"
                  || value === "price-asc"
                  || value === "price-desc"
                  || value === "name"
                ) setSort(value);
              }}>
                <option value="featured">Featured</option>
                <option value="price-asc">Price: low to high</option>
                <option value="price-desc">Price: high to low</option>
                <option value="name">Name: A to Z</option>
              </select>
            </label>
          </div>
          {category && subcategoriesQuery.data && subcategoriesQuery.data.length > 0 && (
            <div className="subcategory-card-grid" aria-label="Shop by subcategory">
              <button type="button" className={`subcategory-card ${subcategory === "" ? "active" : ""}`} onClick={() => setSubcategory("")}>
                <img
                  src={categoryImageUrlFor(category, categoriesQuery.data?.find((item) => item.slug === category)?.image_url ?? "")}
                  alt=""
                  loading="lazy"
                  onError={(event) => {
                    const fallback = categoryImageFor(category);
                    if (event.currentTarget.getAttribute("src") !== fallback) {
                      event.currentTarget.src = fallback;
                    }
                  }}
                />
                <strong>All {categoriesQuery.data?.find((item) => item.slug === category)?.name ?? "products"}</strong>
              </button>
              {subcategoriesQuery.data.map((item) => (
                <button type="button" key={item.id} className={`subcategory-card ${subcategory === item.name ? "active" : ""}`} onClick={() => setSubcategory(item.name)}>
                  <img
                    src={item.image_url || productPlaceholderFor(category)}
                    alt={item.image_alt || `${item.name} image placeholder`}
                    loading="lazy"
                    onError={(event) => {
                      const fallback = categoryImageFor(category);
                      if (event.currentTarget.getAttribute("src") !== fallback) {
                        event.currentTarget.src = fallback;
                      }
                    }}
                  />
                  <strong>{subcategoryLabelFor(category, item.name)}</strong>
                  {item.image_alt.toLowerCase().includes("needs approval") && <small>Image needs admin setup</small>}
                </button>
              ))}
            </div>
          )}
          {categoriesQuery.isError && <p className="inline-error" role="alert">Categories couldn't load. Check that the MEATIFY API is running, then refresh.</p>}
          {productsQuery.isPending ? (
            <div className="product-grid" aria-label="Loading products">{[1, 2, 3, 4].map((item) => <div className="product-skeleton" key={item} />)}</div>
          ) : productsQuery.isError ? (
            <div className="state-card" role="alert"><h3>We couldn't load the fresh picks.</h3><p>Make sure the backend is running and try again.</p><button className="outline-button" onClick={() => void productsQuery.refetch()}>Try again</button></div>
          ) : products.length === 0 ? (
            <div className="state-card"><h3>No cuts found</h3><p>Try another search or explore all fresh cuts.</p><button className="outline-button" onClick={() => { setQuery(""); setCategory(""); }}>Show all cuts</button></div>
          ) : (
            <div className="product-grid">
              {productGroups.map((variations, index) => {
                const groupKey = variations[0].variation_group || variations[0].slug;
                const product = variations.find((item) => item.id === selectedVariations[groupKey]) ?? variations[0];
                const inCart = cart.find((line) => line.product.id === product.id)?.quantity ?? 0;
                const isLiked = liked.includes(product.slug);
                const discountPercent = productDiscountPercent(product.price_paise, product.compare_at_price_paise);
                return (
                  <article className="product-card" key={groupKey}>
                    <div className="product-image-wrap">
                        <button type="button" className="product-image-button" onClick={() => showProductDetail(product)} aria-label={`View details for ${product.name}`}>
                          <img src={productImageFor(product)} alt={productImageAltFor(product)} loading={index > 2 ? "lazy" : "eager"} onError={(event) => { event.currentTarget.src = productPlaceholderFor(product.category.slug); }} />
                        </button>
                      {discountPercent !== null && <span className="product-discount-badge">{discountPercent}% off</span>}
                      <button className={`wishlist-button ${isLiked ? "liked" : ""}`} aria-label={`${isLiked ? "Remove" : "Add"} ${product.name} ${isLiked ? "from" : "to"} wishlist`} aria-pressed={isLiked} onClick={() => toggleWishlist(product)}>
                        <Heart size={17} fill={isLiked ? "currentColor" : "none"} />
                      </button>
                      <span className="cut-index">{String(index + 1).padStart(2, "0")}</span>
                    </div>
                    <div className="product-copy">
                      <div className="product-category">{product.category.name}</div>
                      <h3><button className="product-detail-link" onClick={() => showProductDetail(product)}>{product.name}</button></h3>
                      <p>{product.description}</p>
                      {variations.length > 1 && (
                        <label className="variation-picker">
                          <span>Cut / pack size</span>
                          <select
                            aria-label={`Cut or pack size for ${product.name}`}
                            value={product.id}
                            onChange={(event) => setSelectedVariations({
                              ...selectedVariations,
                              [groupKey]: Number(event.target.value),
                            })}
                          >
                            {variations.map((variation) => (
                              <option key={variation.id} value={variation.id}>
                                {variation.unit_label} · {money(variation.price_paise)}
                              </option>
                            ))}
                          </select>
                        </label>
                      )}
                      <div className="product-bottom">
                        <div className="product-price-stack">
                          <strong>{money(product.price_paise)}</strong><span> / {product.unit_label} · Net wt.</span>
                          {discountPercent !== null && <del>{money(product.compare_at_price_paise ?? 0)}</del>}
                        </div>
                        <button className={`add-button ${inCart ? "added" : ""}`} disabled={product.available_quantity === 0} onClick={() => addToCart(product)} aria-label={`Add ${product.name} to basket`}>
                          {product.available_quantity === 0 ? "Out of stock" : inCart ? <><Check size={15} /> Added ({inCart})</> : <><Plus size={16} /> Add</>}
                        </button>
                      </div>
                      <small className="stock-status">{product.available_quantity === 0 ? "Currently unavailable" : "In stock"}</small>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
          <div className="catalog-foot"><span>Showing {productGroups.length} of {productTotal} fresh picks</span><button onClick={() => { setCategory(""); setSubcategory(""); setQuery(""); }}>Browse the full range <ArrowDown size={14} /></button></div>
          {productsQuery.hasNextPage && (
            <button className="outline-button load-more-products" onClick={() => void productsQuery.fetchNextPage()} disabled={productsQuery.isFetchingNextPage}>
              {productsQuery.isFetchingNextPage ? "Loading more..." : `Load more products (${products.length} of ${productTotal})`}
            </button>
          )}
        </section>

        <ProductShelf
          id="popular"
          eyebrow="POPULAR THIS MONTH"
          title="Popular products"
          description="Customer favourites from the last 30 days of delivered orders."
          products={popularQuery.data?.items ?? []}
          isError={popularQuery.isError}
          onSelect={showProductDetail}
          onAdd={addToCart}
        />

        <section className="why-meatify" id="why" aria-label="Why MEATIFY is different">
          <div className="spotlight-head">
            <div>
              <div className="eyebrow"><span className="eyebrow-line" /> THE MEATIFY DIFFERENCE</div>
              <h2>Why home cooks <em>switch to us.</em></h2>
            </div>
            <p>Built from the ground up for freshness, hygiene, and honest pricing across Chicken, Mutton, Seafood & Eggs.</p>
          </div>
          <div className="why-grid">
            <article className="why-card">
              <Award size={20} />
              <strong>4 Focused Specialties</strong>
              <p>We sell only Chicken, Mutton, Fish & Seafood, and Eggs—no 5,000-SKU warehouse clutter or months-old frozen stock.</p>
            </article>
            <article className="why-card">
              <Clock size={20} />
              <strong>Cut After You Order</strong>
              <p>Every curry cut, fillet, and steak is trimmed and hygienically vacuum-packed fresh after your order is confirmed.</p>
            </article>
            <article className="why-card">
              <ShieldCheck size={20} />
              <strong>Zero Chemicals or Glaze</strong>
              <p>Strictly free from ammonia washes, formalin, chlorine rinses, antibiotic residues, and artificial water-glazing.</p>
            </article>
            <article className="why-card">
              <Leaf size={20} />
              <strong>Direct Farm & Coast</strong>
              <p>Daily morning sourcing from vetted Karnataka poultry farms, pasture goat rearers, and coastal landing centres.</p>
            </article>
          </div>
        </section>

        <section className="story-banner" id="about">
          <div className="story-image" />
          <div className="story-copy" id="story">
            <div className="eyebrow"><span className="eyebrow-line" /> A LITTLE MORE CARE</div>
            <h2>From the source.<br />With <em>goodness.</em></h2>
            <p>Great meals begin long before the kitchen. We work with trusted partners, take care with every cut, and never compromise on freshness.</p>
            <a href="#promise" className="text-link">The MEATIFY promise <ArrowRight size={16} /></a>
          </div>
          <div className="story-number">02<span> / 03</span></div>
        </section>

        <section className="newsletter">
          <div><span className="eyebrow">FRESHNESS, RIGHT TO YOUR DOOR</span><h2>Good food is <em>closer.</em></h2></div>
          <p>Check if our fresh cuts are available in your Bangalore neighbourhood.</p>
          <button className="primary-button" onClick={() => { setPinInput(pincode); setLocationOpen(true); setLocationMessage(""); }}>Check your PIN code <ArrowRight size={17} /></button>
        </section>
      </main>

      <SiteFooter />

      {locationOpen && (
        <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setLocationOpen(false); }}>
          <section className="location-modal" role="dialog" aria-modal="true" aria-labelledby="location-title">
            <button className="modal-close" onClick={() => setLocationOpen(false)} aria-label="Close"><X size={19} /></button>
            <div className="modal-icon"><MapPin size={22} /></div>
            <div className="eyebrow">FRESHNESS, RIGHT TO YOUR DOOR</div>
            <h2 id="location-title">Where should we <em>deliver?</em></h2>
            <p>Delivering across all Bangalore locations. Search by area name, enter a 6-digit PIN code, or use your current location.</p>
            <button
              type="button"
              className="outline-button current-location-button"
              onClick={detectCurrentLocation}
              disabled={detectingLocation}
            >
              <LocateFixed size={15} /> {detectingLocation ? "Detecting location..." : "Use current location"}
            </button>
            <form onSubmit={submitPincode}>
              <input
                autoFocus
                value={pinInput}
                onChange={(event) => setPinInput(event.target.value)}
                placeholder="Area name (e.g. Indiranagar) or 6-digit PIN"
                aria-label="Area name or 6-digit PIN code"
                required
              />
              <button className="primary-button" disabled={checkingPin}>{checkingPin ? "Checking..." : "Check area"} <ArrowRight size={16} /></button>
            </form>
            {locationMessage && <p className={`location-result ${locationMessage.startsWith("Good news") ? "success" : ""}`} role="status">{locationMessage}</p>}
            {areasQuery.data && areasQuery.data.length > 0 && (
              <div className="area-suggestions" aria-label="Matching Bangalore areas">
                {areasQuery.data.slice(0, 8).map((item) => (
                  <button
                    key={item.pincode}
                    type="button"
                    className={`area-chip ${pincode === item.pincode ? "active" : ""}`}
                    onClick={() => applyServiceableArea(item)}
                  >
                    <strong>{item.area}</strong>
                    <span>{item.pincode}</span>
                  </button>
                ))}
              </div>
            )}
            <small className="modal-footnote">Delivering across all Bangalore PIN codes (560001–560110).</small>
          </section>
        </div>
      )}

      {cartOpen && (
        <div className="drawer-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) { setCartOpen(false); setCheckoutOpen(false); } }}>
          <aside className="cart-drawer" role="dialog" aria-modal="true" aria-labelledby="cart-title">
            <div className="drawer-head"><div><span className="eyebrow">{checkoutOpen ? "YOUR ORDER" : "YOUR GOOD THINGS"}</span><h2 id="cart-title">{checkoutOpen ? "Checkout" : <>My basket <span>({count})</span></>}</h2></div><button className="icon-button" onClick={() => { setCartOpen(false); setCheckoutOpen(false); }} aria-label="Close basket"><X size={21} /></button></div>
            {checkoutOpen ? (
              <CheckoutPanel
                cart={cart}
                onBack={() => setCheckoutOpen(false)}
                onOrdered={() => updateCart([])}
              />
            ) : cart.length === 0 ? (
              <div className="empty-cart"><ShoppingBag size={34} /><h3>Your basket is waiting.</h3><p>Pick something fresh for dinner.</p><button className="primary-button" onClick={() => { setCartOpen(false); document.getElementById("shop")?.scrollIntoView({ behavior: "smooth" }); }}>Explore fresh cuts <ArrowRight size={16} /></button></div>
            ) : (
              <>
                {cartSyncMessage && <p className="portal-error" role="alert">{cartSyncMessage}</p>}
                <div className="basket-actions">
                  <p>{count} {count === 1 ? "item" : "items"} · saved on this device</p>
                  <button type="button" className="basket-clear-button" onClick={() => void clearBasket()} disabled={cartActionBusy}>
                    {cartActionBusy ? "Clearing..." : "Clear basket"}
                  </button>
                </div>
                <div className="cart-lines">
                  {cart.map(({ product, quantity }) => (
                    <div className="cart-line" key={product.id}>
                      <img
                        src={productImageFor(product)}
                        alt={productImageAltFor(product)}
                        onError={(event) => { event.currentTarget.src = productPlaceholderFor(product.category.slug); }}
                      />
                      <div className="cart-line-copy">
                        <strong>{product.name}</strong>
                        <small>{product.unit_label} · {money(product.price_paise)} each</small>
                        <div className="quantity-control">
                          <button aria-label={`Remove one ${product.name}`} onClick={() => changeQuantity(product.id, -1)}><Minus size={13} /></button>
                          <span>{quantity}</span>
                          <button
                            aria-label={`Add one ${product.name}`}
                            onClick={() => changeQuantity(product.id, 1)}
                            disabled={quantity >= Math.min(50, product.available_quantity)}
                          ><Plus size={13} /></button>
                        </div>
                        <button className="basket-remove-button" type="button" onClick={() => removeCartLine(product.id)}>
                          <Trash2 size={13} /> Remove
                        </button>
                      </div>
                      <strong className="line-total">{money(product.price_paise * quantity)}</strong>
                    </div>
                  ))}
                </div>
                <div className="cart-summary">
                  <div className="cart-subtotal"><span>Subtotal</span><strong>{money(subtotal)}</strong></div>
                  <DeliveryQuote
                    pincode={pincode}
                    subtotalPaise={subtotal}
                    onChoosePincode={() => { setPinInput(pincode); setLocationOpen(true); setLocationMessage(""); }}
                  />
                  <button className="primary-button checkout-button" onClick={() => setCheckoutOpen(true)}>Checkout <ArrowRight size={16} /></button>
                  <p>Your basket is saved on this device.</p>
                </div>
              </>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}

export default App;
