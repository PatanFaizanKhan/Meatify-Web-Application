import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Minus, Plus, ShoppingBag } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { fetchProductDetail, fetchProducts, setCartItem } from "./api";
import { cartCount, readCart, saveCart, type CartLine } from "./cart";
import { productImageAltFor, productImageFor, productPlaceholderFor } from "./productMedia";
import { productDiscountPercent } from "./productPricing";
import { groupProducts } from "./productGroups";
import { readStoredUser } from "./session";
import type { Product } from "./types";

const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(paise / 100);

export default function ProductDetailsPage() {
  const { slug } = useParams<{ slug: string }>();
  const [selectedVariationId, setSelectedVariationId] = useState<number | null>(null);
  const [selectedImageUrl, setSelectedImageUrl] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [cart, setCart] = useState<CartLine[]>(readCart);
  const [message, setMessage] = useState("");
  const [cartSyncError, setCartSyncError] = useState("");
  const productQuery = useQuery({
    queryKey: ["product-detail", slug],
    queryFn: () => fetchProductDetail(slug as string),
    enabled: Boolean(slug),
  });
  const detail = productQuery.data;
  const product = detail?.variations.find((item) => item.id === selectedVariationId) ?? detail;
  const relatedQuery = useQuery({
    queryKey: ["related-products", product?.category.slug, product?.id],
    queryFn: () => fetchProducts({ category: product?.category.slug, in_stock: true, limit: 16 }),
    enabled: Boolean(product),
    staleTime: 60_000,
  });
  const relatedGroups = product
    ? groupProducts(relatedQuery.data?.items ?? [])
        .filter((items) => (items[0].variation_group || items[0].slug) !== (product.variation_group || product.slug))
        .slice(0, 4)
    : [];
  const existingQuantity = cart.find((line) => line.product.id === product?.id)?.quantity ?? 0;
  const quantityAvailableToAdd = product ? Math.max(0, product.available_quantity - existingQuantity) : 0;
  const discountPercent = product
    ? productDiscountPercent(product.price_paise, product.compare_at_price_paise)
    : null;

  useEffect(() => {
    setSelectedVariationId(null);
    setSelectedImageUrl("");
    setQuantity(1);
    setCart(readCart());
    setMessage("");
    setCartSyncError("");
  }, [slug]);

  useEffect(() => {
    document.title = product ? `${product.name} | MEATIFY` : "Product | MEATIFY";
    return () => {
      document.title = "MEATIFY — Freshness, delivered.";
    };
  }, [product]);

  function addToCart(selected: Product) {
    const available = Math.max(0, selected.available_quantity - (
      cart.find((line) => line.product.id === selected.id)?.quantity ?? 0
    ));
    if (available < quantity) {
      setMessage(available > 0
        ? `Only ${available} more ${selected.unit_label} unit(s) are available.`
        : "This product is no longer available in the requested quantity.");
      return;
    }

    const found = cart.find((line) => line.product.id === selected.id);
    const next = found
      ? cart.map((line) => line.product.id === selected.id
          ? { ...line, quantity: line.quantity + quantity }
          : line)
      : [...cart, { product: selected, quantity }];
    saveCart(next);
    setCart(next);
    setMessage(`${quantity} × ${selected.name} added to your basket.`);
    setCartSyncError("");
    if (readStoredUser()) {
      const newQuantity = next.find((line) => line.product.id === selected.id)?.quantity ?? quantity;
      void setCartItem(selected.id, newQuantity).catch(() => {
        setCartSyncError("The item is saved on this device, but account basket sync failed. Try again before checkout.");
      });
    }
  }

  return (
    <div className="standalone-product-page">
      <header className="standalone-product-header">
        <Link className="brand" to="/" aria-label="MEATIFY home">
          <img className="brand-logo" src="/meatify-logo.svg" alt="" />
          <span className="brand-word">MEATIFY<span className="brand-period">.</span><small>FRESHNESS, DELIVERED</small></span>
        </Link>
        <nav aria-label="Product navigation">
          <Link className="text-link" to="/#shop"><ArrowLeft size={16} /> Back to shop</Link>
          <Link className="primary-button" to="/?basket=open" aria-label={`View basket, ${cartCount(cart)} items`}>
            <ShoppingBag size={16} /> Basket ({cartCount(cart)})
          </Link>
        </nav>
      </header>

      <main className="standalone-product-content">
        <Link className="product-back-link" to="/#shop"><ArrowLeft size={15} /> Continue shopping</Link>
        {productQuery.isPending ? (
          <div className="product-detail-state" role="status">Loading product details...</div>
        ) : productQuery.isError || !product ? (
          <div className="product-detail-state" role="alert">
            <h1>Product details unavailable</h1>
            <p>This product may no longer be available. Please return to the catalogue.</p>
            <Link className="outline-button" to="/#shop">Browse products</Link>
          </div>
        ) : (
          <>
            <article className="product-detail-layout standalone-product-layout">
              <div>
                <img
                  className="product-detail-image"
                  src={selectedImageUrl || productImageFor(product)}
                  alt={product.images.find((image) => image.image_url === selectedImageUrl)?.alt_text || productImageAltFor(product)}
                  loading="eager"
                  onError={(event) => {
                    event.currentTarget.src = productPlaceholderFor(product.category.slug);
                  }}
                />
                {product.images.length > 1 && (
                  <div className="product-detail-thumbnails">
                    {product.images.map((image) => (
                      <button
                        key={image.id}
                        type="button"
                        aria-label={`View ${image.alt_text || `${product.name} image`}`}
                        aria-pressed={selectedImageUrl === image.image_url}
                        onClick={() => setSelectedImageUrl(image.image_url)}
                      >
                        <img src={image.image_url} alt="" loading="lazy" />
                      </button>
                    ))}
                  </div>
                )}
                {!product.image_url && product.images.length === 0 && (
                  <small className="missing-asset-note">
                    Matching product photography is not configured. The category-specific placeholder is shown until an administrator uploads an exact product image.
                  </small>
                )}
              </div>

              <div className="product-detail-copy">
                <span className="eyebrow">{product.category.name} · {product.subcategory || "Fresh selection"}</span>
                <h1>{product.name}</h1>
                <p>{product.description || "Fresh product details will be updated by the store team."}</p>
                {detail && detail.variations.length > 1 && (
                  <label className="variation-picker">
                    <span>Choose weight or package</span>
                    <select
                      aria-label="Choose weight or package"
                      value={product.id}
                      onChange={(event) => {
                        setSelectedVariationId(Number(event.target.value));
                        setSelectedImageUrl("");
                        setQuantity(1);
                        setMessage("");
                      }}
                    >
                      {detail.variations.map((variation) => (
                        <option value={variation.id} key={variation.id}>
                          {variation.unit_label} · {money(variation.price_paise)}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
                <p className="detail-stock">
                  {product.available_quantity > 0
                    ? `${product.available_quantity} available`
                    : "Currently out of stock"}
                </p>
                <div className="detail-purchase-row">
                  <div className="detail-price-stack">
                    <strong>{money(product.price_paise)} <small>/ {product.unit_label}</small></strong>
                    {discountPercent !== null && (
                      <span className="product-discount">
                        <del>{money(product.compare_at_price_paise ?? 0)}</del>
                        <b>{discountPercent}% off</b>
                      </span>
                    )}
                  </div>
                  <div className="detail-quantity-control" aria-label="Choose quantity">
                    <button
                      type="button"
                      aria-label={`Decrease quantity of ${product.name}`}
                      disabled={quantity <= 1}
                      onClick={() => setQuantity((current) => Math.max(1, current - 1))}
                    ><Minus size={15} /></button>
                    <output aria-live="polite">{quantity}</output>
                    <button
                      type="button"
                      aria-label={`Increase quantity of ${product.name}`}
                      disabled={quantity >= quantityAvailableToAdd}
                      onClick={() => setQuantity((current) => Math.min(quantityAvailableToAdd, current + 1))}
                    ><Plus size={15} /></button>
                  </div>
                  <button
                    className="primary-button"
                    disabled={quantityAvailableToAdd < quantity}
                    onClick={() => addToCart(product)}
                  >
                    {product.available_quantity === 0
                      ? "Out of stock"
                      : quantityAvailableToAdd < quantity
                        ? "Stock limit reached"
                        : "Add to basket"} <Plus size={16} />
                  </button>
                </div>
                {message && <p className="product-page-success" role="status">{message}</p>}
                {cartSyncError && <p className="inline-error" role="alert">{cartSyncError}</p>}
              </div>
            </article>

            {relatedQuery.isError && <p className="inline-error" role="alert">Related products couldn't load.</p>}
            {relatedGroups.length > 0 && (
              <section className="related-products product-page-related" aria-labelledby="related-products-title">
                <h2 id="related-products-title">You may also like</h2>
                <div className="related-products-grid">
                  {relatedGroups.map((variations) => {
                    const relatedProduct = variations.find((item) => item.available_quantity > 0) ?? variations[0];
                    return (
                      <Link
                        className="related-product"
                        key={variations[0].variation_group || relatedProduct.slug}
                        to={`/products/${encodeURIComponent(relatedProduct.slug)}`}
                      >
                        <img src={productImageFor(relatedProduct)} alt={productImageAltFor(relatedProduct)} loading="lazy" />
                        <strong>{relatedProduct.name}</strong>
                        <span>{money(relatedProduct.price_paise)} / {relatedProduct.unit_label}</span>
                      </Link>
                    );
                  })}
                </div>
              </section>
            )}
          </>
        )}
      </main>
    </div>
  );
}
