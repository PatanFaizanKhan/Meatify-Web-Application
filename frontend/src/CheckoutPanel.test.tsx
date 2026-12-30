import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CheckoutPanel from "./CheckoutPanel";
import type { Address, AuthSession, Order } from "./types";
import type { CartLine } from "./cart";

const mocks = vi.hoisted(() => ({
  createAddress: vi.fn(),
  applyCheckoutCoupon: vi.fn(),
  checkServiceability: vi.fn(),
  fetchAddresses: vi.fn(),
  loginCustomer: vi.fn(),
  placeCashOrder: vi.fn(),
  registerCustomer: vi.fn(),
  setCartItem: vi.fn(),
}));

vi.mock("./api", () => mocks);

function renderCheckoutPanel(props: React.ComponentProps<typeof CheckoutPanel>) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <CheckoutPanel {...props} />
    </QueryClientProvider>,
  );
}

const session: AuthSession = {
  access_token: "test-token",
  token_type: "bearer",
  user: {
    id: 8,
    email: "cook@example.com",
    full_name: "A Home Cook",
    phone: null,
    role: "customer",
  },
};

const address: Address = {
  id: 17,
  label: "Home",
  recipient_name: "A Home Cook",
  phone: "+919876543210",
  line1: "12 Example Road",
  line2: "",
  landmark: "",
  pincode: "560038",
};

const order: Order = {
  id: 22,
  order_number: "MFABC123",
  status: "confirmed",
  payment_method: "cod",
  payment_status: "pending",
  pincode: "560038",
  delivery_recipient_name: "A Home Cook",
  delivery_phone: "+919876543210",
  delivery_line1: "12 Example Road",
  delivery_line2: "",
  delivery_landmark: "",
  subtotal_paise: 57800,
  delivery_fee_paise: 0,
  discount_paise: 0,
  total_paise: 57800,
  delivery_slot: "Next available",
  created_at: "2026-12-22T00:00:00Z",
  items: [],
};

const cart: CartLine[] = [{
  product: {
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
    category: {
      id: 1, name: "Chicken", slug: "chicken", description: "",
      image_url: "", image_alt: "", sort_order: 1, is_active: true,
    },
  },
  quantity: 2,
}];

function signIn() {
  mocks.loginCustomer.mockResolvedValue(session);
  fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "+919876543210" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Correct1!" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

describe("checkout panel", () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
    sessionStorage.clear();
    localStorage.clear();
  });

  it("authenticates, syncs the basket, saves delivery details, and places a COD order", async () => {
    mocks.setCartItem.mockResolvedValue(undefined);
    mocks.fetchAddresses.mockResolvedValue([]);
    mocks.createAddress.mockResolvedValue(address);
    mocks.placeCashOrder.mockResolvedValue(order);
    mocks.checkServiceability.mockResolvedValue({
      pincode: "560038",
      serviceable: true,
      delivery_fee_paise: 0,
      minimum_order_paise: 49900,
      free_delivery_threshold_paise: 50000,
      estimated_delivery_minutes: 90,
      area: "Indiranagar",
    });
    const onOrdered = vi.fn();
    localStorage.setItem("meatify-pincode", "560038");

    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered });
    signIn();

    expect(await screen.findByRole("heading", { name: "Order summary" })).toBeInTheDocument();
    expect(screen.getByText("Chicken Curry Cut")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Available payment method" })).toHaveTextContent("Cash on delivery");
    expect(await screen.findByLabelText("Recipient name")).toHaveValue("A Home Cook");
    expect(mocks.setCartItem).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Phone"), { target: { value: "+919876543210" } });
    fireEvent.change(screen.getByLabelText("Address line"), { target: { value: "12 Example Road" } });
    fireEvent.click(screen.getByRole("button", { name: "Save address and place order" }));

    expect(await screen.findByText(/MFABC123/)).toBeInTheDocument();
    expect(mocks.setCartItem).toHaveBeenCalledWith(1, 2);
    expect(mocks.createAddress).toHaveBeenCalledWith(expect.objectContaining({
      recipient_name: "A Home Cook",
      line1: "12 Example Road",
      pincode: "560038",
    }));
    expect(mocks.placeCashOrder).toHaveBeenCalledWith(
      { address_id: 17, pincode: "560038" },
      expect.any(String),
    );
    await waitFor(() => expect(onOrdered).toHaveBeenCalledOnce());
    expect(sessionStorage.getItem("meatify-access-token")).toBe("test-token");
  });

  it("keeps checkout disabled until saved addresses finish loading", async () => {
    sessionStorage.setItem("meatify-access-token", "test-token");
    sessionStorage.setItem("meatify-user", JSON.stringify(session.user));
    localStorage.setItem("meatify-pincode", "560038");
    mocks.fetchAddresses.mockReturnValue(new Promise(() => {}));
    mocks.checkServiceability.mockResolvedValue({
      pincode: "560038",
      serviceable: true,
      delivery_fee_paise: 2500,
      minimum_order_paise: 0,
      free_delivery_threshold_paise: null,
      estimated_delivery_minutes: 90,
      area: "Indiranagar",
    });

    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered: vi.fn() });

    expect(await screen.findByText("₹25")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Place cash-on-delivery order" })).toBeDisabled();
  });

  it("allows a below-minimum order and preserves the delivery fee", async () => {
    mocks.setCartItem.mockResolvedValue(undefined);
    mocks.placeCashOrder.mockResolvedValue(order);
    mocks.fetchAddresses.mockResolvedValue([address]);
    mocks.checkServiceability.mockResolvedValue({
      pincode: "560038",
      serviceable: true,
      delivery_fee_paise: 2500,
      minimum_order_paise: 60000,
      free_delivery_threshold_paise: null,
      estimated_delivery_minutes: 90,
      area: "Indiranagar",
    });

    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered: vi.fn() });
    signIn();

    expect(await screen.findByText("₹25")).toBeInTheDocument();
    expect(screen.queryByText(/minimum order/i)).not.toBeInTheDocument();
    await screen.findByLabelText("Saved address");
    fireEvent.click(screen.getByRole("button", { name: "Place cash-on-delivery order" }));

    expect(await screen.findByText(/MFABC123/)).toBeInTheDocument();
    expect(mocks.placeCashOrder).toHaveBeenCalledWith(
      { address_id: 17, pincode: "560038" },
      expect.any(String),
    );
  });

  it("applies a server-validated coupon and sends it with the COD order", async () => {
    sessionStorage.setItem("meatify-access-token", "test-token");
    sessionStorage.setItem("meatify-user", JSON.stringify(session.user));
    mocks.setCartItem.mockResolvedValue(undefined);
    mocks.fetchAddresses.mockResolvedValue([address]);
    mocks.checkServiceability.mockResolvedValue({
      pincode: "560038",
      serviceable: true,
      delivery_fee_paise: 2500,
      minimum_order_paise: 0,
      free_delivery_threshold_paise: null,
      estimated_delivery_minutes: 90,
      area: "Indiranagar",
    });
    mocks.applyCheckoutCoupon.mockResolvedValue({
      code: "SAVE10",
      description: "Ten percent off",
      subtotal_paise: 57800,
      discount_paise: 4000,
    });
    mocks.placeCashOrder.mockResolvedValue(order);

    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered: vi.fn() });
    await screen.findByLabelText("Saved address");
    fireEvent.change(screen.getByRole("textbox", { name: "Coupon code" }), { target: { value: "save10" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));

    expect(await screen.findByRole("status")).toHaveTextContent("SAVE10 applied — save ₹40.00");
    expect(screen.getByText("Coupon discount")).toBeInTheDocument();
    expect(screen.getByText("₹563")).toBeInTheDocument();
    expect(mocks.setCartItem).toHaveBeenCalledWith(1, 2);
    expect(mocks.applyCheckoutCoupon).toHaveBeenCalledWith("SAVE10");
    fireEvent.click(screen.getByRole("button", { name: "Place cash-on-delivery order" }));

    await waitFor(() => {
      expect(mocks.placeCashOrder).toHaveBeenCalledWith(
        { address_id: 17, pincode: "560038" },
        expect.any(String),
        "SAVE10",
      );
    });
  });

  it("syncs a persisted basket for an already-authenticated customer before checkout", async () => {
    sessionStorage.setItem("meatify-access-token", "test-token");
    sessionStorage.setItem("meatify-user", JSON.stringify(session.user));
    mocks.setCartItem.mockResolvedValue(undefined);
    mocks.fetchAddresses.mockResolvedValue([address]);
    mocks.checkServiceability.mockResolvedValue({
      pincode: "560038",
      serviceable: true,
      delivery_fee_paise: 2500,
      minimum_order_paise: 49900,
      free_delivery_threshold_paise: 50000,
      estimated_delivery_minutes: 90,
      area: "Indiranagar",
    });
    mocks.placeCashOrder.mockResolvedValue(order);
    const onOrdered = vi.fn();

    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered });
    await screen.findByLabelText("Saved address");
    fireEvent.click(await screen.findByRole("button", { name: "Place cash-on-delivery order" }));

    expect(await screen.findByText(/MFABC123/)).toBeInTheDocument();
    expect(mocks.setCartItem).toHaveBeenCalledWith(1, 2);
    expect(mocks.setCartItem.mock.invocationCallOrder[0]).toBeLessThan(
      mocks.placeCashOrder.mock.invocationCallOrder[0],
    );
    expect(onOrdered).toHaveBeenCalledOnce();
  });

  it("keeps the basket when the checkout API rejects the order", async () => {
    sessionStorage.setItem("meatify-access-token", "test-token");
    sessionStorage.setItem("meatify-user", JSON.stringify(session.user));
    localStorage.setItem("meatify-cart-v1", JSON.stringify(cart));
    mocks.setCartItem.mockResolvedValue(undefined);
    mocks.fetchAddresses.mockResolvedValue([address]);
    mocks.checkServiceability.mockResolvedValue({
      pincode: "560038",
      serviceable: true,
      delivery_fee_paise: 2500,
      minimum_order_paise: 0,
      free_delivery_threshold_paise: null,
      estimated_delivery_minutes: 90,
      area: "Indiranagar",
    });
    mocks.placeCashOrder.mockRejectedValue(new Error("Order failed"));
    const onOrdered = vi.fn();

    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered });
    await screen.findByLabelText("Saved address");
    fireEvent.click(await screen.findByRole("button", { name: "Place cash-on-delivery order" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "We couldn't complete that request. Please try again.",
    );
    expect(JSON.parse(localStorage.getItem("meatify-cart-v1") || "[]")).toHaveLength(1);
    expect(onOrdered).not.toHaveBeenCalled();
  });

  it("blocks order placement when the selected address is not serviceable", async () => {
    mocks.fetchAddresses.mockResolvedValue([{ ...address, pincode: "560999" }]);
    mocks.checkServiceability.mockResolvedValue({
      pincode: "560999",
      serviceable: false,
      delivery_fee_paise: null,
      minimum_order_paise: 0,
      free_delivery_threshold_paise: null,
      estimated_delivery_minutes: null,
      area: "Inactive Area",
    });

    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered: vi.fn() });
    signIn();

    expect(await screen.findByText(/not available to PIN code 560999/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Place cash-on-delivery order" })).toBeDisabled();
    expect(mocks.placeCashOrder).not.toHaveBeenCalled();
  });

  it("submits only one order when the place-order action is triggered twice", async () => {
    sessionStorage.setItem("meatify-access-token", "test-token");
    sessionStorage.setItem("meatify-user", JSON.stringify(session.user));
    mocks.setCartItem.mockResolvedValue(undefined);
    mocks.fetchAddresses.mockResolvedValue([address]);
    mocks.checkServiceability.mockResolvedValue({
      pincode: "560038",
      serviceable: true,
      delivery_fee_paise: 2500,
      minimum_order_paise: 0,
      free_delivery_threshold_paise: null,
      estimated_delivery_minutes: 90,
      area: "Indiranagar",
    });
    mocks.placeCashOrder.mockResolvedValue(order);

    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered: vi.fn() });
    await screen.findByLabelText("Saved address");
    const placeOrder = await screen.findByRole("button", { name: "Place cash-on-delivery order" });
    fireEvent.click(placeOrder);
    fireEvent.click(placeOrder);

    await waitFor(() => expect(mocks.placeCashOrder).toHaveBeenCalledOnce());
  });

  it("creates an account with name, email, phone and confirmed password", async () => {
    mocks.registerCustomer.mockResolvedValue(session);
    mocks.setCartItem.mockResolvedValue(undefined);
    mocks.fetchAddresses.mockResolvedValue([]);

    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered: vi.fn() });
    fireEvent.click(screen.getByRole("button", { name: "New to MEATIFY? Create an account" }));

    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "A Home Cook" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "cook@example.com" } });
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "+919876543210" } });
    fireEvent.change(screen.getByLabelText("Create password"), { target: { value: "Correct1!" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "Correct1!" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByLabelText("Recipient name")).toHaveValue("A Home Cook");
    expect(mocks.registerCustomer).toHaveBeenCalledWith({
      full_name: "A Home Cook",
      email: "cook@example.com",
      phone: "+919876543210",
      password: "Correct1!",
    });
  });

  it("toggles password visibility and sends existing passwords to authentication", async () => {
    renderCheckoutPanel({ cart, onBack: vi.fn(), onOrdered: vi.fn() });
    mocks.loginCustomer.mockReturnValue(new Promise(() => {}));

    const passwordInput = screen.getByLabelText("Password");
    expect(passwordInput).toHaveAttribute("type", "password");

    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(passwordInput).toHaveAttribute("type", "text");

    fireEvent.click(screen.getByRole("button", { name: "Hide password" }));
    expect(passwordInput).toHaveAttribute("type", "password");

    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "+919876543210" } });
    fireEvent.change(passwordInput, { target: { value: "weakpass" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => expect(mocks.loginCustomer).toHaveBeenCalledWith({
      phone: "+919876543210",
      password: "weakpass",
    }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
