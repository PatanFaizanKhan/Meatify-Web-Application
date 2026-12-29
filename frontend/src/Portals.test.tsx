import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import CustomerLoginPage from "./CustomerLoginPage";
import CustomerPasswordResetPage from "./CustomerPasswordResetPage";
import AccountPage from "./OrdersPage";
import AdminDashboard from "./AdminDashboard";
import DeliveryPortal from "./DeliveryPortal";
import type { AuthSession, DeliveryAssignment, Order } from "./types";

const mocks = vi.hoisted(() => ({
  adjustInventory: vi.fn(),
  assignDelivery: vi.fn(),
  cancelOrder: vi.fn(),
  changeCustomerPassword: vi.fn(),
  confirmCustomerPasswordReset: vi.fn(),
  createAdminStaff: vi.fn(),
  deleteAdminPincode: vi.fn(),
  deleteAdminProductImage: vi.fn(),
  fetchAdminCustomers: vi.fn(),
  fetchAdminCategories: vi.fn(),
  fetchAdminProductImages: vi.fn(),
  fetchAdminDashboard: vi.fn(),
  fetchAdminInventory: vi.fn(),
  fetchAdminOrders: vi.fn(),
  fetchAdminPincodes: vi.fn(),
  fetchAdminProducts: vi.fn(),
  fetchAdminStaff: vi.fn(),
  fetchAdminSubcategories: vi.fn(),
  fetchCategories: vi.fn(),
  fetchDeliveryAssignments: vi.fn(),
  fetchOrderTimeline: vi.fn(),
  fetchOrders: vi.fn(),
  loginCustomer: vi.fn(),
  registerCustomer: vi.fn(),
  requestCustomerPasswordReset: vi.fn(),
  saveAdminPincode: vi.fn(),
  saveAdminProductImage: vi.fn(),
  saveAdminProduct: vi.fn(),
  uploadAdminProductImage: vi.fn(),
  setAdminOrderStatus: vi.fn(),
  updateDeliveryStatus: vi.fn(),
}));

vi.mock("./api", () => mocks);

const customerSession: AuthSession = {
  access_token: "customer-token",
  token_type: "bearer",
  user: {
    id: 21,
    email: "customer@example.com",
    full_name: "MEATIFY Customer",
    phone: "+919876543210",
    role: "customer",
    must_change_password: false,
  },
};

const adminSession: AuthSession = {
  ...customerSession,
  user: { ...customerSession.user, id: 22, role: "admin" },
};

const deliverySession: AuthSession = {
  ...customerSession,
  user: { ...customerSession.user, id: 23, role: "delivery" },
};

const order: Order = {
  id: 7,
  order_number: "MFORDER7",
  status: "confirmed",
  payment_method: "cod",
  payment_status: "pending",
  pincode: "560038",
  delivery_recipient_name: "MEATIFY Customer",
  delivery_phone: "+919876543210",
  delivery_line1: "12 Example Road",
  delivery_line2: "",
  delivery_landmark: "",
  subtotal_paise: 57800,
  delivery_fee_paise: 0,
  total_paise: 57800,
  delivery_slot: "Next available",
  created_at: "2026-12-22T00:00:00Z",
  items: [{
    product_id: 1,
    product_name: "Chicken Curry Cut",
    variant_label: "500 g",
    quantity: 2,
    unit_price_paise: 28900,
    line_total_paise: 57800,
  }],
};

const assignment: DeliveryAssignment = {
  id: 14,
  order_id: order.id,
  partner_user_id: 23,
  status: "assigned",
  assigned_at: "2026-12-22T00:00:00Z",
  delivered_at: null,
  order: { ...order, status: "ready_for_pickup" },
};

function renderPortal(element: React.ReactElement) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}>{element}</QueryClientProvider>);
}

describe("customer and staff portals", () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
    sessionStorage.clear();
  });

  it("shows customer order history and allows an eligible COD cancellation", async () => {
    mocks.loginCustomer.mockResolvedValue(customerSession);
    mocks.fetchOrders.mockResolvedValue([order]);
    mocks.fetchOrderTimeline.mockResolvedValue([
      { status: "confirmed", note: "", created_at: "2026-12-22T00:00:00Z" },
    ]);
    mocks.cancelOrder.mockResolvedValue({ ...order, status: "cancelled" });

    renderPortal(<AccountPage />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: customerSession.user.email } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Correct1!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("MFORDER7")).toBeInTheDocument();
    expect(screen.getByText("2 × Chicken Curry Cut — ₹578")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "View order timeline" }));
    expect(await screen.findByRole("list", { name: "Order status timeline" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel order" }));
    await waitFor(() => expect(mocks.cancelOrder.mock.calls[0][0]).toBe(order.id));
  });

  it("serves the customer login page directly and accepts existing passwords", async () => {
    mocks.loginCustomer.mockResolvedValue(customerSession);
    renderPortal(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<CustomerLoginPage />} />
          <Route path="/account" element={<p>Order history destination</p>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: "Freshness, delivered." })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: customerSession.user.email } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "old" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Order history destination")).toBeInTheDocument();
    expect(mocks.loginCustomer).toHaveBeenCalledWith({
      email: customerSession.user.email,
      password: "old",
    });
  });

  it("requests customer password recovery without exposing account existence", async () => {
    mocks.requestCustomerPasswordReset.mockResolvedValue({
      message: "If an active customer account matches that email, password reset instructions will be sent.",
    });
    renderPortal(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<CustomerLoginPage />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Forgot password?" }));
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: customerSession.user.email } });
    fireEvent.click(screen.getByRole("button", { name: "Send reset link" }));

    expect(await screen.findByRole("status")).toHaveTextContent("If an active customer account");
    expect(mocks.requestCustomerPasswordReset).toHaveBeenCalledWith(customerSession.user.email);
  });

  it("completes customer password reset from the emailed token", async () => {
    mocks.confirmCustomerPasswordReset.mockResolvedValue(customerSession);
    renderPortal(
      <MemoryRouter initialEntries={["/reset-password?token=one-time-reset-token-123456"]}>
        <Routes>
          <Route path="/reset-password" element={<CustomerPasswordResetPage />} />
          <Route path="/account" element={<p>Order history destination</p>} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "NewCorrectHorse10!" } });
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "NewCorrectHorse10!" } });
    fireEvent.click(screen.getByRole("button", { name: "Reset password" }));

    expect(await screen.findByText("Order history destination")).toBeInTheDocument();
    expect(mocks.confirmCustomerPasswordReset).toHaveBeenCalledWith({
      token: "one-time-reset-token-123456",
      new_password: "NewCorrectHorse10!",
    });
  });

  it("requires a temporary delivery password to be changed before portal access", async () => {
    const temporaryDeliverySession: AuthSession = {
      ...deliverySession,
      user: { ...deliverySession.user, must_change_password: true },
    };
    mocks.loginCustomer.mockResolvedValue(temporaryDeliverySession);
    mocks.changeCustomerPassword.mockResolvedValue(deliverySession);
    mocks.fetchDeliveryAssignments.mockResolvedValue([]);

    renderPortal(<DeliveryPortal />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: deliverySession.user.email } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "temporary" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: "Set a new password" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "MyNewStrongPass10!" } });
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "MyNewStrongPass10!" } });
    fireEvent.click(screen.getByRole("button", { name: "Change password" }));

    expect(await screen.findByText("My delivery jobs")).toBeInTheDocument();
    expect(mocks.changeCustomerPassword).toHaveBeenCalledWith({
      current_password: "temporary",
      new_password: "MyNewStrongPass10!",
    });
  });

  it("keeps the existing password policy for registration", async () => {
    renderPortal(<AccountPage />);
    fireEvent.click(screen.getByRole("button", { name: "New to MEATIFY? Create an account" }));
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "MEATIFY Customer" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: customerSession.user.email } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "weak" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/at least 8 characters/);
    expect(mocks.registerCustomer).not.toHaveBeenCalled();
  });

  it("shows protected admin summary metrics", async () => {
    mocks.loginCustomer.mockResolvedValue(adminSession);
    mocks.fetchAdminDashboard.mockResolvedValue({
      products: 7,
      customers: 4,
      open_orders: 2,
      low_stock: 1,
      total_orders: 8,
      total_revenue_paise: 80000,
      today_orders: 2,
      today_revenue_paise: 20000,
      pending_orders: 2,
      completed_orders: 3,
    });
    mocks.fetchAdminOrders.mockResolvedValue([]);
    mocks.fetchAdminPincodes.mockResolvedValue([]);
    mocks.fetchAdminInventory.mockResolvedValue([]);
    mocks.fetchAdminCustomers.mockResolvedValue([]);
    mocks.fetchAdminProducts.mockResolvedValue([]);
    mocks.fetchAdminStaff.mockResolvedValue([]);
    mocks.fetchAdminSubcategories.mockResolvedValue([]);
    mocks.fetchAdminCategories.mockResolvedValue([{ id: 1, name: "Chicken", slug: "chicken", description: "" }]);
    mocks.fetchAdminProductImages.mockResolvedValue([]);

    renderPortal(<AdminDashboard />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: adminSession.user.email } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Correct1!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Active products")).toBeInTheDocument();
    expect(screen.getByText("Open orders")).toBeInTheDocument();
    expect(screen.getByText("Low-stock products")).toBeInTheDocument();
    expect(mocks.fetchAdminDashboard).toHaveBeenCalledOnce();

    fireEvent.click(screen.getByRole("button", { name: "team" }));
    expect(await screen.findByRole("heading", { name: "Team access" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Delivery Partner" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "delivery@example.com" } });
    fireEvent.change(screen.getByLabelText("Temporary password"), { target: { value: "SecureTemporaryPass9!" } });
    fireEvent.click(screen.getByRole("button", { name: "Create team account" }));

    await waitFor(() => {
      expect(mocks.createAdminStaff).toHaveBeenCalledWith({
        full_name: "Delivery Partner",
        email: "delivery@example.com",
        password: "SecureTemporaryPass9!",
        phone: null,
        role: "delivery",
      });
    });
  });

  it("lets a delivery partner progress only an assigned ready job", async () => {
    mocks.loginCustomer.mockResolvedValue(deliverySession);
    mocks.fetchDeliveryAssignments
      .mockResolvedValueOnce([assignment])
      .mockResolvedValueOnce([{ ...assignment, status: "accepted" }])
      .mockResolvedValue([{ ...assignment, status: "picked_up" }]);
    mocks.updateDeliveryStatus.mockResolvedValue({
      ...assignment,
      status: "out_for_delivery",
      order: { ...assignment.order, status: "out_for_delivery" },
    });

    renderPortal(<DeliveryPortal />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: deliverySession.user.email } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Correct1!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("MFORDER7")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "+919876543210" })).toHaveAttribute("href", "tel:+919876543210");
    expect(screen.getByRole("link", { name: "Open delivery address in Maps" })).toHaveAttribute(
      "href",
      expect.stringContaining("google.com/maps/search"),
    );
    fireEvent.change(screen.getByLabelText("Delivery note (optional)"), {
      target: { value: "Customer contacted" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Accept delivery" }));
    await waitFor(() => {
      expect(mocks.updateDeliveryStatus.mock.calls[0]).toEqual([
        assignment.id,
        "accepted",
        "Customer contacted",
      ]);
    });
    fireEvent.click(await screen.findByRole("button", { name: "Mark picked up" }));
    await waitFor(() => {
      expect(mocks.updateDeliveryStatus).toHaveBeenCalledWith(
        assignment.id,
        "picked_up",
        "",
      );
    });
    fireEvent.click(await screen.findByRole("button", { name: "Mark out for delivery" }));
    await waitFor(() => {
      expect(mocks.updateDeliveryStatus).toHaveBeenCalledWith(
        assignment.id,
        "out_for_delivery",
        "",
      );
    });
  });
});
