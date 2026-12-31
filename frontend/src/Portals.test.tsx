import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import CustomerLoginPage from "./CustomerLoginPage";
import CustomerPasswordResetPage from "./CustomerPasswordResetPage";
import AccountPage from "./OrdersPage";
import AdminDashboard from "./AdminDashboard";
import DeliveryPortal from "./DeliveryPortal";
import { saveSession } from "./session";
import type { AuthSession, DeliveryAssignment, Order } from "./types";

const mocks = vi.hoisted(() => ({
  adjustInventory: vi.fn(),
  assignDelivery: vi.fn(),
  cancelOrder: vi.fn(),
  changeCustomerPassword: vi.fn(),
  confirmCustomerPasswordReset: vi.fn(),
  createAdminStaff: vi.fn(),
  createAddress: vi.fn(),
  deactivateAdminProduct: vi.fn(),
  deleteAddress: vi.fn(),
  deleteAdminCoupon: vi.fn(),
  deleteAdminPincode: vi.fn(),
  deleteAdminProductImage: vi.fn(),
  fetchAdminCustomers: vi.fn(),
  fetchAdminCoupons: vi.fn(),
  fetchAdminCategories: vi.fn(),
  fetchAdminProductImages: vi.fn(),
  fetchAdminDashboard: vi.fn(),
  fetchAdminReviews: vi.fn(),
  fetchAdminInventory: vi.fn(),
  fetchAdminSalesReport: vi.fn(),
  fetchAdminOrders: vi.fn(),
  fetchAdminPincodes: vi.fn(),
  fetchAdminProducts: vi.fn(),
  fetchAdminStaff: vi.fn(),
  fetchAdminSubcategories: vi.fn(),
  fetchCategories: vi.fn(),
  fetchDeliveryAssignments: vi.fn(),
  fetchAddresses: vi.fn(),
  fetchCustomerNotifications: vi.fn(),
  fetchCustomerProfile: vi.fn(),
  fetchMyReviews: vi.fn(),
  fetchNotificationPreferences: vi.fn(),
  fetchOrderTimeline: vi.fn(),
  fetchOrders: vi.fn(),
  fetchWishlist: vi.fn(),
  loginCustomer: vi.fn(),
  loginPortal: vi.fn(),
  markCustomerNotificationRead: vi.fn(),
  moderateProductReview: vi.fn(),
  reorderOrder: vi.fn(),
  removeWishlistItem: vi.fn(),
  registerCustomer: vi.fn(),
  requestCustomerPasswordReset: vi.fn(),
  saveAdminPincode: vi.fn(),
  saveAdminCoupon: vi.fn(),
  saveNotificationPreferences: vi.fn(),
  saveAdminProductImage: vi.fn(),
  saveAdminProduct: vi.fn(),
  uploadAdminProductImage: vi.fn(),
  setAdminOrderStatus: vi.fn(),
  submitProductReview: vi.fn(),
  updateCustomerProfile: vi.fn(),
  updateAdminStaff: vi.fn(),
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

const savedAddress = {
  id: 8,
  label: "Home",
  recipient_name: "MEATIFY Customer",
  phone: "+919876543210",
  line1: "12 Example Road",
  line2: "",
  landmark: "",
  pincode: "560038",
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
  discount_paise: 0,
  total_paise: 57800,
  delivery_slot: "Next available",
  created_at: "2026-12-22T00:00:00Z",
  items: [{
    id: 1,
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

function renderPortal(element: React.ReactElement, initialEntry?: string, withRouter = false) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      {initialEntry !== undefined || withRouter
        ? <MemoryRouter initialEntries={[initialEntry ?? "/"]}>{element}</MemoryRouter>
        : element}
    </QueryClientProvider>,
  );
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
    mocks.fetchCustomerProfile.mockResolvedValue(customerSession.user);
    mocks.fetchAddresses.mockResolvedValue([savedAddress]);
    mocks.fetchWishlist.mockResolvedValue([]);
    mocks.fetchMyReviews.mockResolvedValue([]);
    mocks.fetchCustomerNotifications.mockResolvedValue([]);
    mocks.fetchNotificationPreferences.mockResolvedValue({ promotional_offers_enabled: false });
    mocks.fetchOrderTimeline.mockResolvedValue([
      { status: "confirmed", note: "", created_at: "2026-12-22T00:00:00Z" },
    ]);
    mocks.cancelOrder.mockResolvedValue({ ...order, status: "cancelled" });

    renderPortal(<AccountPage />, undefined, true);
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: customerSession.user.phone } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Correct1!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("MFORDER7")).toBeInTheDocument();
    expect(screen.getByText("2 × Chicken Curry Cut (500 g) — ₹578")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "View order timeline" }));
    expect(await screen.findByRole("list", { name: "Order status timeline" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel order" }));
    await waitFor(() => expect(mocks.cancelOrder.mock.calls[0][0]).toBe(order.id));

    fireEvent.click(screen.getByRole("button", { name: "Personal information" }));
    expect(await screen.findByDisplayValue("MEATIFY Customer")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Saved addresses" }));
    expect(await screen.findByText("12 Example Road")).toBeInTheDocument();
  });

  it("serves the customer login page directly and accepts existing passwords", async () => {
    mocks.loginCustomer.mockResolvedValue(customerSession);
    renderPortal(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<CustomerLoginPage />} />
          <Route path="/" element={<p>Storefront dashboard</p>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: "Freshness, delivered." })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: customerSession.user.phone } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "old" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Storefront dashboard")).toBeInTheDocument();
    expect(mocks.loginCustomer).toHaveBeenCalledWith({
      phone: customerSession.user.phone,
      password: "old",
    });
  });

  it("collects a phone number and confirms the password during customer registration", async () => {
    mocks.registerCustomer.mockResolvedValue(customerSession);
    renderPortal(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<CustomerLoginPage />} />
          <Route path="/" element={<p>Storefront dashboard</p>} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "New to MEATIFY? Create an account" }));
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "MEATIFY Customer" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: customerSession.user.email } });
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: customerSession.user.phone } });
    fireEvent.change(screen.getByLabelText("Create password"), { target: { value: "StrongPassword10!" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "StrongPassword10!" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByText("Storefront dashboard")).toBeInTheDocument();
    expect(mocks.registerCustomer).toHaveBeenCalledWith({
      full_name: "MEATIFY Customer",
      email: customerSession.user.email,
      phone: customerSession.user.phone,
      password: "StrongPassword10!",
    });
  });

  it("returns an already signed-in customer visiting login to the storefront", async () => {
    saveSession(customerSession);
    renderPortal(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<CustomerLoginPage />} />
          <Route path="/" element={<p>Storefront dashboard</p>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Storefront dashboard")).toBeInTheDocument();
  });

  it("does not submit customer registration when the password confirmation differs", async () => {
    renderPortal(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<CustomerLoginPage />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "New to MEATIFY? Create an account" }));
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "MEATIFY Customer" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: customerSession.user.email } });
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: customerSession.user.phone } });
    fireEvent.change(screen.getByLabelText("Create password"), { target: { value: "StrongPassword10!" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "DifferentPassword10!" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("The passwords do not match.");
    expect(mocks.registerCustomer).not.toHaveBeenCalled();
  });

  it("requests customer password recovery without exposing account existence", async () => {
    mocks.requestCustomerPasswordReset.mockResolvedValue({
      message: "If an active account matches that email, password reset instructions will be sent.",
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

    expect(await screen.findByRole("status")).toHaveTextContent("If an active account");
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

  it("offers the shared email reset flow on the Admin login page", async () => {
    mocks.requestCustomerPasswordReset.mockResolvedValue({
      message: "If an active account matches that email, password reset instructions will be sent.",
    });

    renderPortal(<AdminDashboard />, "/admin/login");
    fireEvent.click(screen.getByRole("button", { name: "Forgot password?" }));
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: adminSession.user.email } });
    fireEvent.click(screen.getByRole("button", { name: "Send reset link" }));

    expect(await screen.findByRole("status")).toHaveTextContent("If an active account");
    expect(mocks.requestCustomerPasswordReset).toHaveBeenCalledWith(adminSession.user.email);
  });

  it("submits only phone and password and displays the Admin login API error", async () => {
    mocks.loginPortal.mockRejectedValue({
      isAxiosError: true,
      response: {
        status: 401,
        data: { detail: "Phone number or password is incorrect" },
      },
    });

    renderPortal(<AdminDashboard />, "/admin/login");
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "+919876543210" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "IncorrectPass9!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Phone number or password is incorrect",
    );
    expect(mocks.loginPortal).toHaveBeenCalledWith("admin", {
      phone: "+919876543210",
      password: "IncorrectPass9!",
    });
  });

  it("displays validation messages from structured login API errors", async () => {
    mocks.loginPortal.mockRejectedValue({
      isAxiosError: true,
      response: {
        status: 422,
        data: {
          detail: [
            { msg: "Phone number has an invalid format" },
            { msg: "Password is required" },
          ],
        },
      },
    });

    renderPortal(<AdminDashboard />, "/admin/login");
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "9999999999" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "some-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Phone number has an invalid format; Password is required",
    );
  });

  it("distinguishes an unreachable API from an authentication response", async () => {
    mocks.loginPortal.mockRejectedValue({
      isAxiosError: true,
      request: {},
    });

    renderPortal(<AdminDashboard />, "/admin/login");
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "9999999999" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "SomePassword10!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Could not reach the Meatify API",
    );
    expect(screen.getByRole("alert")).toHaveTextContent("CORS configuration");
  });

  it("rejects a Delivery account at the Admin login page", async () => {
    mocks.loginPortal.mockResolvedValue(deliverySession);
    renderPortal(<AdminDashboard />, "/admin/login");
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: deliverySession.user.phone } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "DeliveryPass9!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("This account does not have permission");
    expect(mocks.fetchAdminDashboard).not.toHaveBeenCalled();
  });

  it("redirects an authenticated Admin from the login route to the dashboard", async () => {
    mocks.loginPortal.mockResolvedValue(adminSession);
    mocks.fetchAdminSalesReport.mockResolvedValue([]);
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/admin/login"]}>
          <Routes>
            <Route path="/admin/login" element={<AdminDashboard />} />
            <Route path="/admin" element={<p>Admin dashboard destination</p>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: adminSession.user.phone } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "AdminPass9!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Admin dashboard destination")).toBeInTheDocument();
  });

  it("returns an Admin to the dashboard after an emailed password reset", async () => {
    mocks.confirmCustomerPasswordReset.mockResolvedValue(adminSession);
    renderPortal(
      <Routes>
        <Route path="/reset-password" element={<CustomerPasswordResetPage />} />
        <Route path="/admin" element={<p>Admin destination</p>} />
      </Routes>,
      "/reset-password?token=admin-reset-token-1234567890",
    );

    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "NewAdminSecurePass10!" } });
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "NewAdminSecurePass10!" } });
    fireEvent.click(screen.getByRole("button", { name: "Reset password" }));

    expect(await screen.findByText("Admin destination")).toBeInTheDocument();
  });

  it("uses the temporary Admin token to set the required first password", async () => {
    const temporaryAdminSession: AuthSession = {
      ...adminSession,
      user: { ...adminSession.user, must_change_password: true },
    };
    mocks.loginPortal.mockResolvedValue(temporaryAdminSession);
    mocks.changeCustomerPassword.mockResolvedValue(adminSession);
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={["/admin/login"]}>
          <Routes>
            <Route path="/admin/login" element={<AdminDashboard />} />
            <Route path="/admin" element={<p>Admin dashboard destination</p>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: adminSession.user.phone } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "temporary-admin-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Set a new password" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("New password"), { target: { value: "NewAdminSecurePass10!" } });
    fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: "NewAdminSecurePass10!" } });
    fireEvent.click(screen.getByRole("button", { name: "Change password" }));

    expect(await screen.findByText("Admin dashboard destination")).toBeInTheDocument();
    expect(mocks.changeCustomerPassword).toHaveBeenCalledWith(
      {
        current_password: "temporary-admin-password",
        new_password: "NewAdminSecurePass10!",
      },
      temporaryAdminSession.access_token,
    );
    expect(sessionStorage.getItem("meatify-access-token")).toBe(adminSession.access_token);
  });

  it("requires a temporary delivery password to be changed before portal access", async () => {
    const temporaryDeliverySession: AuthSession = {
      ...deliverySession,
      user: { ...deliverySession.user, must_change_password: true },
    };
    mocks.loginPortal.mockResolvedValue(temporaryDeliverySession);
    mocks.changeCustomerPassword.mockResolvedValue(deliverySession);
    mocks.fetchDeliveryAssignments.mockResolvedValue([]);

    renderPortal(<DeliveryPortal />, "/delivery/login");
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: deliverySession.user.phone } });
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
    }, temporaryDeliverySession.access_token);
  });

  it("keeps the existing password policy for registration", async () => {
    renderPortal(<AccountPage />, undefined, true);
    fireEvent.click(screen.getByRole("button", { name: "New to MEATIFY? Create an account" }));
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "MEATIFY Customer" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: customerSession.user.email } });
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: customerSession.user.phone } });
    fireEvent.change(screen.getByLabelText("Create password"), { target: { value: "weak" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "weak" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/at least 8 characters/);
    expect(mocks.registerCustomer).not.toHaveBeenCalled();
  });

  it("shows protected admin summary metrics", async () => {
    mocks.loginPortal.mockResolvedValue(adminSession);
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
    const unassignedOrder = {
      ...order,
      delivery_partner_id: null,
      delivery_partner_name: null,
      delivery_partner_phone: null,
      delivery_assignment_status: null,
    };
    const assignedOrder = {
      ...unassignedOrder,
      delivery_partner_id: 38,
      delivery_partner_name: "Existing Delivery Partner",
      delivery_partner_phone: "9988776656",
      delivery_assignment_status: "assigned",
    };
    const reassignedOrder = {
      ...unassignedOrder,
      delivery_partner_id: 39,
      delivery_partner_name: "Second Delivery Partner",
      delivery_partner_phone: "9988776655",
      delivery_assignment_status: "assigned",
    };
    mocks.fetchAdminOrders
      .mockResolvedValueOnce([unassignedOrder])
      .mockResolvedValueOnce([assignedOrder])
      .mockResolvedValueOnce([reassignedOrder])
      .mockResolvedValue([assignedOrder]);
    mocks.fetchAdminPincodes.mockResolvedValue([]);
    mocks.fetchAdminCoupons.mockResolvedValue([]);
    mocks.fetchAdminSalesReport.mockResolvedValue([{
      date: "2026-12-22",
      total_orders: 3,
      paid_orders: 2,
      revenue_paise: 90700,
    }]);
    mocks.fetchAdminInventory.mockResolvedValue([]);
    mocks.fetchAdminCustomers.mockResolvedValue([]);
    mocks.fetchAdminProducts.mockResolvedValue([]);
    mocks.fetchAdminStaff.mockResolvedValue([]);
    mocks.fetchAdminSubcategories.mockResolvedValue([]);
    mocks.fetchAdminCategories.mockResolvedValue([{ id: 1, name: "Chicken", slug: "chicken", description: "" }]);
    mocks.fetchAdminProductImages.mockResolvedValue([]);
    const existingDeliveryStaff = {
      id: 38,
      email: "existing-delivery@example.com",
      full_name: "Existing Delivery Partner",
      phone: "9988776656",
      role: "delivery",
      is_active: true,
      must_change_password: false,
    };
    mocks.fetchAdminStaff.mockResolvedValue([
      existingDeliveryStaff,
      {
        ...existingDeliveryStaff,
        id: 39,
        full_name: "Second Delivery Partner",
        phone: "9988776655",
      },
    ]);
    mocks.fetchAdminReviews.mockResolvedValue([{
      id: 13,
      product_id: 1,
      product_name: "Chicken Curry Cut",
      order_item_id: 3,
      rating: 5,
      body: "Fresh and well packed.",
      status: "pending",
      created_at: "2026-12-29T10:00:00Z",
      reviewer: "Verified customer",
    }]);

    renderPortal(<AdminDashboard />, "/admin/login");
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: adminSession.user.phone } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Correct1!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Active products")).toBeInTheDocument();
    expect(screen.getByText("Open orders")).toBeInTheDocument();
    expect(screen.getByText("Low-stock products")).toBeInTheDocument();
    expect(mocks.fetchAdminDashboard).toHaveBeenCalledOnce();

    fireEvent.click(screen.getByRole("button", { name: "team" }));
    expect(await screen.findByRole("heading", { name: "Team access" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Delivery Partner" } });
    expect(screen.queryByLabelText("Email")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Temporary password"), { target: { value: "SecureTemporaryPass9!" } });
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "9123456789" } });
    fireEvent.click(screen.getByRole("button", { name: "Create team account" }));

    await waitFor(() => {
      expect(mocks.createAdminStaff).toHaveBeenCalledWith({
        full_name: "Delivery Partner",
        password: "SecureTemporaryPass9!",
        phone: "9123456789",
        role: "delivery",
      });
    });
    mocks.assignDelivery.mockResolvedValue(assignment);
    fireEvent.click(screen.getByRole("button", { name: "orders" }));
    const deliveryPartnerSelect = await screen.findByLabelText("Delivery partner for MFORDER7");
    expect(screen.getByRole("option", {
      name: "Existing Delivery Partner · 9988776656",
    })).toBeInTheDocument();
    fireEvent.change(deliveryPartnerSelect, { target: { value: "38" } });
    fireEvent.click(screen.getByRole("button", { name: "Assign" }));
    await waitFor(() => {
      expect(mocks.assignDelivery).toHaveBeenCalledWith(order.id, 38);
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Delivery assigned to Existing Delivery Partner.",
    );
    expect(await screen.findByText("Assigned to Existing Delivery Partner · 9988776656")).toBeInTheDocument();
    fireEvent.change(deliveryPartnerSelect, { target: { value: "39" } });
    fireEvent.click(screen.getByRole("button", { name: "Reassign" }));
    await waitFor(() => {
      expect(mocks.assignDelivery).toHaveBeenNthCalledWith(2, order.id, 39);
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Delivery assigned to Second Delivery Partner.",
    );
    expect(await screen.findByText("Assigned to Second Delivery Partner · 9988776655")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "team" }));
    expect(await screen.findByRole("heading", { name: "Team access" })).toBeInTheDocument();
    mocks.updateAdminStaff.mockResolvedValue({ ...existingDeliveryStaff, phone: "9988776657" });
    fireEvent.change(screen.getByLabelText("Phone number for Existing Delivery Partner"), {
      target: { value: "9988776657" },
    });
    fireEvent.click(screen.getAllByRole("button", { name: "Save phone" })[0]);
    await waitFor(() => expect(mocks.updateAdminStaff).toHaveBeenCalledWith(38, { phone: "9988776657" }));

    mocks.saveAdminCoupon.mockResolvedValue({
      id: 5,
      code: "SAVE10",
      description: "",
      discount_type: "percentage",
      discount_value: 10,
      max_discount_paise: null,
      minimum_order_paise: 0,
      starts_at: null,
      expires_at: null,
      usage_limit: null,
      usage_count: 0,
      is_active: true,
      created_at: "2026-12-22T00:00:00Z",
    });
    fireEvent.click(screen.getByRole("button", { name: "coupons" }));
    expect(await screen.findByRole("heading", { name: "Coupons" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Code"), { target: { value: "save10" } });
    fireEvent.click(screen.getByRole("button", { name: "Create coupon" }));
    await waitFor(() => {
      expect(mocks.saveAdminCoupon).toHaveBeenCalledWith(
        expect.objectContaining({
          code: "SAVE10",
          discount_type: "percentage",
          discount_value: 10,
          is_active: true,
        }),
        undefined,
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "Sales reports" }));
    expect(await screen.findByText("Daily order counts and collected revenue in Indian Standard Time.")).toBeInTheDocument();
    expect(screen.getByText("₹907")).toBeInTheDocument();

    mocks.moderateProductReview.mockResolvedValue({ status: "approved" });
    fireEvent.click(screen.getByRole("button", { name: "reviews" }));
    expect(await screen.findByRole("heading", { name: "Customer reviews" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(mocks.moderateProductReview).toHaveBeenCalledWith(13, "approved"));
  });

  it("shows Admin preparation steps in order and refreshes the current order status", async () => {
    saveSession(adminSession);
    const confirmedOrder = { ...order, status: "confirmed", delivery_partner_id: 23 };
    const preparingOrder = { ...confirmedOrder, status: "preparing" };
    const readyOrder = { ...confirmedOrder, status: "ready_for_pickup" };
    mocks.fetchAdminOrders
      .mockResolvedValueOnce([confirmedOrder])
      .mockResolvedValueOnce([preparingOrder])
      .mockResolvedValue([readyOrder]);
    mocks.fetchAdminStaff.mockResolvedValue([{
      id: 23,
      email: "delivery@example.com",
      full_name: "Delivery Partner",
      phone: "9988776655",
      role: "delivery",
      is_active: true,
    }]);
    mocks.setAdminOrderStatus.mockImplementation(async (id: number, status: string) => ({
      ...confirmedOrder,
      id,
      status,
    }));

    renderPortal(<AdminDashboard />, "/admin");
    fireEvent.click(await screen.findByRole("button", { name: "orders" }));
    fireEvent.click(await screen.findByRole("button", { name: "Mark preparing" }));
    await waitFor(() => {
      expect(mocks.setAdminOrderStatus).toHaveBeenCalledWith(order.id, "preparing");
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Order status updated to preparing.",
    );
    fireEvent.click(await screen.findByRole("button", { name: "Ready for pickup" }));
    await waitFor(() => {
      expect(mocks.setAdminOrderStatus).toHaveBeenCalledWith(order.id, "ready_for_pickup");
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Order status updated to ready for pickup.",
    );
  });

  it("keeps pickup unavailable until an accepted order is ready for pickup", async () => {
    saveSession(deliverySession);
    mocks.fetchDeliveryAssignments.mockResolvedValue([{
      ...assignment,
      status: "accepted",
      order: { ...assignment.order, status: "preparing" },
    }]);

    renderPortal(<DeliveryPortal />, "/delivery");

    expect(await screen.findByText("Accepted — order preparation is in progress.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mark picked up" })).toBeDisabled();
  });

  it("lets a delivery partner progress only an assigned ready job", async () => {
    mocks.loginPortal.mockResolvedValue(deliverySession);
    mocks.fetchDeliveryAssignments
      .mockResolvedValueOnce([assignment])
      .mockResolvedValueOnce([{ ...assignment, status: "accepted" }])
      .mockResolvedValue([{ ...assignment, status: "picked_up" }]);
    mocks.updateDeliveryStatus.mockResolvedValue({
      ...assignment,
      status: "out_for_delivery",
      order: { ...assignment.order, status: "out_for_delivery" },
    });

    renderPortal(<DeliveryPortal />, "/delivery/login");
    expect(screen.queryByRole("button", { name: "Forgot password?" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: deliverySession.user.phone } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "Correct1!" } });
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(screen.getByLabelText("Password")).toHaveAttribute("type", "text");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("MFORDER7")).toBeInTheDocument();
    expect(screen.getByText("Payment: cod · pending")).toBeInTheDocument();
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
