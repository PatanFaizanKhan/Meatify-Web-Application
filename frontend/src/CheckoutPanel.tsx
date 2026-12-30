import { useEffect, useRef, useState } from "react";
import { isAxiosError } from "axios";
import DeliveryQuote from "./DeliveryQuote";
import {
  applyCheckoutCoupon,
  createAddress,
  fetchAddresses,
  placeCashOrder,
  setCartItem,
} from "./api";
import type { Address, AddressWrite, AuthSession, CouponApplication, User } from "./types";
import { cartSubtotalPaise, type CartLine } from "./cart";
import { useDeliveryQuote } from "./useDeliveryQuote";
import CustomerSignIn from "./CustomerSignIn";
import { productImageAltFor, productImageFor, productPlaceholderFor } from "./productMedia";
import { readStoredUser, saveSession as persistSession } from "./session";

interface Props {
  cart: CartLine[];
  onBack: () => void;
  onOrdered: () => void;
}

const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(paise / 100);

function errorMessage(error: unknown): string {
  if (isAxiosError<{ detail?: string }>(error) && error.response?.data.detail) {
    return error.response.data.detail;
  }
  return "We couldn't complete that request. Please try again.";
}

const initialAddress = (): AddressWrite => ({
  label: "Home",
  recipient_name: "",
  phone: "",
  line1: "",
  line2: "",
  landmark: "",
  pincode: localStorage.getItem("meatify-pincode") || "",
});

export default function CheckoutPanel({ cart, onBack, onOrdered }: Props) {
  const [user, setUser] = useState<User | null>(readStoredUser);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [addressesLoaded, setAddressesLoaded] = useState(false);
  const [selectedAddressId, setSelectedAddressId] = useState("");
  const [addingAddress, setAddingAddress] = useState(false);
  const [address, setAddress] = useState<AddressWrite>(initialAddress);
  const [message, setMessage] = useState("");
  const [couponCode, setCouponCode] = useState("");
  const [appliedCoupon, setAppliedCoupon] = useState<CouponApplication | null>(null);
  const [couponBusy, setCouponBusy] = useState(false);
  const [couponError, setCouponError] = useState("");
  const [busy, setBusy] = useState(false);
  const [orderNumber, setOrderNumber] = useState("");
  const [checkoutIdempotencyKey, setCheckoutIdempotencyKey] = useState<string | null>(null);
  const submitLock = useRef(false);
  const subtotal = cartSubtotalPaise(cart);
  const selectedAddress = addresses.find((item) => item.id === Number(selectedAddressId));
  const deliveryPincode = addingAddress
    ? address.pincode
    : selectedAddress?.pincode || address.pincode;
  const quote = useDeliveryQuote(deliveryPincode, subtotal);
  const canPlaceOrder = Boolean(quote.data?.serviceable);

  useEffect(() => {
    if (!user) return;
    setAddressesLoaded(false);
    setAddress((current) => ({
      ...current,
      recipient_name: current.recipient_name || user.full_name,
      phone: current.phone || user.phone || "",
    }));
    void fetchAddresses()
      .then((saved) => {
        setAddresses(saved);
        if (saved.length) setSelectedAddressId(String(saved[0].id));
        else setAddingAddress(true);
        setAddressesLoaded(true);
      })
      .catch((error: unknown) => {
        setAddingAddress(true);
        setMessage(errorMessage(error));
        setAddressesLoaded(true);
      });
  }, [user]);

  function saveAuthenticatedSession(session: AuthSession) {
    persistSession(session);
    setUser(session.user);
    setMessage("");
  }

  async function handleCustomerAuthenticated(session: AuthSession) {
    saveAuthenticatedSession(session);
  }

  async function submitCoupon(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!user || !couponCode.trim()) return;
    setCouponBusy(true);
    setCouponError("");
    try {
      for (const item of cart) {
        await setCartItem(item.product.id, item.quantity);
      }
      const result = await applyCheckoutCoupon(couponCode.trim());
      setAppliedCoupon(result);
      setCouponCode(result.code);
    } catch (error) {
      setAppliedCoupon(null);
      setCouponError(errorMessage(error));
    } finally {
      setCouponBusy(false);
    }
  }

  async function submitOrder(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!user || submitLock.current) return;
    if (cart.length === 0) {
      setMessage("Your basket is empty. Add products before placing an order.");
      return;
    }
    submitLock.current = true;
    setBusy(true);
    setMessage("");
    try {
      for (const item of cart) {
        await setCartItem(item.product.id, item.quantity);
      }
      let addressId = Number(selectedAddressId);
      let pincode = addresses.find((item) => item.id === addressId)?.pincode || "";
      if (addingAddress || !addressId) {
        const saved = await createAddress(address);
        addressId = saved.id;
        pincode = saved.pincode;
        setAddresses((current) => [...current, saved]);
        setSelectedAddressId(String(saved.id));
        setAddingAddress(false);
      }
      const requestKey = checkoutIdempotencyKey || crypto.randomUUID();
      if (!checkoutIdempotencyKey) setCheckoutIdempotencyKey(requestKey);
      const order = appliedCoupon
        ? await placeCashOrder(
            { address_id: addressId, pincode },
            requestKey,
            appliedCoupon.code,
          )
        : await placeCashOrder({ address_id: addressId, pincode }, requestKey);
      setOrderNumber(order.order_number);
      setCheckoutIdempotencyKey(null);
      onOrdered();
    } catch (error) {
      setMessage(errorMessage(error));
    } finally {
      submitLock.current = false;
      setBusy(false);
    }
  }

  function updateAddress(field: keyof AddressWrite, value: string) {
    setAddress((current) => ({ ...current, [field]: value }));
  }

  if (orderNumber) {
    return (
      <div className="checkout-panel checkout-success" role="status">
        <h3>Order placed</h3>
        <p>Your order number is <strong>{orderNumber}</strong>.</p>
        <p>Payment is due on delivery.</p>
        <button className="primary-button" onClick={onBack}>Continue shopping</button>
      </div>
    );
  }

  return (
    <div className="checkout-panel">
      {!user ? (
        <CustomerSignIn onAuthenticated={handleCustomerAuthenticated} />
      ) : (
        <>
          <div className="checkout-intro">
            <h3>Delivery details</h3>
            <p>Signed in as {user.email}</p>
          </div>
          <section className="checkout-order-summary" aria-labelledby="checkout-summary-title">
            <h4 id="checkout-summary-title">Order summary</h4>
            <ul>
              {cart.map(({ product, quantity }) => (
                <li key={product.id}>
                  <img
                    src={productImageFor(product)}
                    alt={productImageAltFor(product)}
                    onError={(event) => {
                      event.currentTarget.src = productPlaceholderFor(product.category.slug);
                    }}
                  />
                  <span className="checkout-summary-item">
                    <strong>{product.name}</strong>
                    <small>{quantity} × {product.unit_label} · {money(product.price_paise)} each</small>
                  </span>
                  <strong>{money(product.price_paise * quantity)}</strong>
                </li>
              ))}
            </ul>
            <div className="checkout-summary-total">
              <span>Subtotal</span><strong>{money(subtotal)}</strong>
            </div>
          </section>
          <DeliveryQuote
            pincode={deliveryPincode}
            subtotalPaise={subtotal}
            discountPaise={appliedCoupon?.discount_paise ?? 0}
          />
          <section className="checkout-coupon" aria-label="Coupon code">
            {appliedCoupon ? (
              <div>
                <p role="status">
                  {appliedCoupon.code} applied — save ₹{(appliedCoupon.discount_paise / 100).toFixed(2)}
                </p>
                <button
                  className="checkout-text-button"
                  type="button"
                  onClick={() => {
                    setAppliedCoupon(null);
                    setCouponCode("");
                    setCouponError("");
                  }}
                >
                  Remove coupon
                </button>
              </div>
            ) : (
              <form onSubmit={submitCoupon}>
                <label htmlFor="checkout-coupon-code">Coupon code</label>
                <div className="checkout-coupon-entry">
                  <input
                    id="checkout-coupon-code"
                    value={couponCode}
                    onChange={(event) => setCouponCode(event.target.value.toUpperCase())}
                    maxLength={40}
                    autoComplete="off"
                  />
                  <button className="outline-button" disabled={couponBusy || !couponCode.trim() || cart.length === 0}>
                    {couponBusy ? "Checking..." : "Apply"}
                  </button>
                </div>
                {couponError && <p className="checkout-error" role="alert">{couponError}</p>}
              </form>
            )}
          </section>
          {addresses.length > 0 && (
            <label>Saved address
              <select
                value={addingAddress ? "new" : selectedAddressId}
                onChange={(event) => {
                  setAddingAddress(event.target.value === "new");
                  setSelectedAddressId(event.target.value === "new" ? "" : event.target.value);
                }}
              >
                {addresses.map((saved) => (
                  <option key={saved.id} value={saved.id}>
                    {saved.label}: {saved.line1}, {saved.pincode}
                  </option>
                ))}
                <option value="new">Add a new address</option>
              </select>
            </label>
          )}
          {!addingAddress && selectedAddress && (
            <address className="checkout-selected-address">
              <strong>{selectedAddress.recipient_name} · {selectedAddress.phone}</strong>
              <span>{selectedAddress.line1}{selectedAddress.line2 ? `, ${selectedAddress.line2}` : ""}</span>
              {selectedAddress.landmark && <span>Near {selectedAddress.landmark}</span>}
              <span>{selectedAddress.pincode}</span>
            </address>
          )}
          {addingAddress && (
            <form onSubmit={submitOrder}>
              <label>Recipient name<input autoComplete="name" value={address.recipient_name} onChange={(event) => updateAddress("recipient_name", event.target.value)} minLength={2} required /></label>
              <label>Phone<input autoComplete="tel" value={address.phone} onChange={(event) => updateAddress("phone", event.target.value)} pattern="\+?[0-9]{10,15}" required /></label>
              <label>Address line<input autoComplete="street-address" value={address.line1} onChange={(event) => updateAddress("line1", event.target.value)} minLength={3} required /></label>
              <label>Address line 2 (optional)<input value={address.line2} onChange={(event) => updateAddress("line2", event.target.value)} /></label>
              <label>Landmark (optional)<input value={address.landmark} onChange={(event) => updateAddress("landmark", event.target.value)} /></label>
              <label>PIN code<input inputMode="numeric" pattern="[0-9]{6}" maxLength={6} value={address.pincode} onChange={(event) => updateAddress("pincode", event.target.value.replace(/\D/g, ""))} required /></label>
              {message && <p className="checkout-error" role="alert">{message}</p>}
              <section className="checkout-payment-method" aria-label="Available payment method">
                <strong>Payment method</strong>
                <label><input type="radio" name="payment-method" checked disabled /> Cash on delivery</label>
                <small>Online payment is not available in this checkout.</small>
              </section>
              <button className="primary-button checkout-button" disabled={busy || !addressesLoaded || cart.length === 0 || !canPlaceOrder}>
                {busy ? "Placing order..." : "Save address and place order"}
              </button>
            </form>
          )}
          {!addingAddress && (
            <form onSubmit={submitOrder}>
              {message && <p className="checkout-error" role="alert">{message}</p>}
              <section className="checkout-payment-method" aria-label="Available payment method">
                <strong>Payment method</strong>
                <label><input type="radio" name="payment-method" checked disabled /> Cash on delivery</label>
                <small>Online payment is not available in this checkout.</small>
              </section>
              <button className="primary-button checkout-button" disabled={busy || !addressesLoaded || cart.length === 0 || !canPlaceOrder}>
                {busy ? "Placing order..." : "Place cash-on-delivery order"}
              </button>
            </form>
          )}
        </>
      )}
      <button className="checkout-text-button" onClick={onBack}>Back to basket</button>
    </div>
  );
}
