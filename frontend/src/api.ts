import axios from "axios";
import type {
  Address,
  AddressWrite,
  AdminDashboard,
  AdminSalesReportDay,
  AdminCoupon,
  AdminPincode,
  AuthSession,
  Category,
  CouponApplication,
  CustomerNotification,
  CustomerRecord,
  DeliveryAssignment,
  InventoryRecord,
  Order,
  OrderTimelineEntry,
  Offer,
  NotificationPreference,
  ProductList,
  ProductRecommendations,
  Product,
  ProductWrite,
  ProductDetail,
  ProductImage,
  ProductReview,
  ProductReviewSummary,
  Serviceability,
  Subcategory,
  User,
} from "./types";

const PRODUCTION_API_BASE_URL = "https://meatify-web-application.onrender.com";

export const resolveApiBaseUrl = (
  configuredApiBaseUrl: string | undefined,
  isProduction: boolean,
) =>
  configuredApiBaseUrl?.trim() ||
  (isProduction ? PRODUCTION_API_BASE_URL : "");

export const api = axios.create({
  baseURL: resolveApiBaseUrl(import.meta.env.VITE_API_BASE_URL, import.meta.env.PROD),
  timeout: 10000,
});

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem("meatify-access-token");
  if (token && !config.headers.Authorization) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export async function fetchCategories(): Promise<Category[]> {
  const { data } = await api.get<Category[]>("/api/v1/categories");
  return data;
}

export async function fetchActiveOffers(): Promise<Offer[]> {
  const { data } = await api.get<Offer[]>("/api/v1/offers");
  return data;
}

export async function fetchSubcategories(category?: string): Promise<Subcategory[]> {
  const { data } = await api.get<Subcategory[]>("/api/v1/subcategories", {
    params: { category: category || undefined },
  });
  return data;
}

export async function fetchAdminSubcategories(categoryId?: number): Promise<Subcategory[]> {
  const { data } = await api.get<Subcategory[]>("/api/v1/admin/subcategories", {
    params: { category_id: categoryId },
  });
  return data;
}

export interface CategoryWrite {
  name: string;
  slug: string;
  description: string;
  image_url: string;
  image_alt: string;
  sort_order: number;
  is_active: boolean;
}

export interface SubcategoryWrite {
  category_id: number;
  name: string;
  slug: string;
  image_url: string;
  image_alt: string;
  sort_order: number;
  is_active: boolean;
}

export interface AdminCouponWrite {
  code: string;
  description: string;
  discount_type: "percentage" | "fixed";
  discount_value: number;
  max_discount_paise: number | null;
  minimum_order_paise: number;
  starts_at: string | null;
  expires_at: string | null;
  usage_limit: number | null;
  is_active: boolean;
}

export async function saveAdminCategory(payload: CategoryWrite, categoryId?: number): Promise<Category> {
  const { data } = categoryId
    ? await api.patch<Category>(`/api/v1/admin/categories/${categoryId}`, payload)
    : await api.post<Category>("/api/v1/admin/categories", payload);
  return data;
}

export async function saveAdminSubcategory(
  payload: SubcategoryWrite,
  subcategoryId?: number,
): Promise<Subcategory> {
  const { data } = subcategoryId
    ? await api.patch<Subcategory>(`/api/v1/admin/subcategories/${subcategoryId}`, payload)
    : await api.post<Subcategory>("/api/v1/admin/subcategories", payload);
  return data;
}

async function uploadMediaImage(url: string, file: File, altText: string): Promise<void> {
  const form = new FormData();
  form.append("file", file);
  form.append("image_alt", altText);
  await api.post(url, form);
}

export async function uploadAdminCategoryImage(categoryId: number, file: File, altText: string): Promise<void> {
  await uploadMediaImage(`/api/v1/admin/categories/${categoryId}/image/upload`, file, altText);
}

export async function uploadAdminSubcategoryImage(subcategoryId: number, file: File, altText: string): Promise<void> {
  await uploadMediaImage(`/api/v1/admin/subcategories/${subcategoryId}/image/upload`, file, altText);
}

export async function fetchProductDetail(slug: string): Promise<ProductDetail> {
  const { data } = await api.get<ProductDetail>(`/api/v1/products/${slug}`);
  return data;
}

export async function fetchAdminCategories(): Promise<Category[]> {
  const { data } = await api.get<Category[]>("/api/v1/admin/categories");
  return data;
}

export async function fetchProducts(params: {
  q?: string;
  category?: string;
  subcategory?: string;
  min_price_paise?: number;
  max_price_paise?: number;
  in_stock?: boolean;
  sort?: "featured" | "price-asc" | "price-desc" | "name" | "bestselling" | "popular";
  limit?: number;
  offset?: number;
}): Promise<ProductList> {
  const { data } = await api.get<ProductList>("/api/v1/products", { params });
  return data;
}

export async function fetchAdminProducts(): Promise<Product[]> {
  const { data } = await api.get<Product[]>("/api/v1/admin/products", {
    params: { limit: 500 },
  });
  return data;
}

export async function saveAdminProduct(
  payload: ProductWrite,
  productId?: number,
): Promise<Product> {
  const { data } = productId
    ? await api.patch<Product>(`/api/v1/admin/products/${productId}`, payload)
    : await api.post<Product>("/api/v1/admin/products", payload);
  return data;
}

export async function deactivateAdminProduct(productId: number): Promise<void> {
  await api.delete(`/api/v1/admin/products/${productId}`);
}

export async function fetchAdminProductImages(productId: number): Promise<ProductImage[]> {
  const { data } = await api.get<ProductImage[]>(`/api/v1/admin/products/${productId}/images`);
  return data;
}

export async function saveAdminProductImage(
  productId: number,
  payload: { image_url: string; alt_text: string; sort_order: number; set_primary: boolean },
  imageId?: number,
): Promise<ProductImage> {
  const { data } = imageId
    ? await api.patch<ProductImage>(
        `/api/v1/admin/products/${productId}/images/${imageId}`,
        payload,
      )
    : await api.post<ProductImage>(
        `/api/v1/admin/products/${productId}/images`,
        payload,
      );
  return data;
}

export async function deleteAdminProductImage(productId: number, imageId: number): Promise<void> {
  await api.delete(`/api/v1/admin/products/${productId}/images/${imageId}`);
}

export async function uploadAdminProductImage(
  productId: number,
  file: File,
  payload: { alt_text: string; sort_order: number; set_primary: boolean },
): Promise<ProductImage> {
  const form = new FormData();
  form.append("file", file);
  form.append("alt_text", payload.alt_text);
  form.append("sort_order", String(payload.sort_order));
  form.append("set_primary", String(payload.set_primary));
  const { data } = await api.post<ProductImage>(
    `/api/v1/admin/products/${productId}/images/upload`,
    form,
  );
  return data;
}

export async function searchServiceAreas(
  q?: string,
  subtotalPaise = 0,
): Promise<Serviceability[]> {
  const { data } = await api.get<Serviceability[]>("/api/v1/serviceability", {
    params: { q: q?.trim() || undefined, subtotal_paise: subtotalPaise },
  });
  return data;
}

export async function checkServiceability(
  pincode: string,
  subtotalPaise = 0,
): Promise<Serviceability> {
  const { data } = await api.get<Serviceability>(`/api/v1/serviceability/${pincode}`, {
    params: { subtotal_paise: subtotalPaise },
  });
  return data;
}

export async function registerCustomer(payload: {
  email: string;
  phone: string;
  password: string;
  full_name: string;
}): Promise<AuthSession> {
  const { data } = await api.post<AuthSession>("/api/v1/auth/register", payload);
  return data;
}

export async function loginCustomer(
  payload:
    | { email: string; phone?: never; password: string }
    | { phone: string; email?: never; password: string },
): Promise<AuthSession> {
  const { data } = await api.post<AuthSession>("/api/v1/auth/login", payload);
  return data;
}

export async function loginPortal(
  role: "admin" | "delivery",
  payload: { phone: string; password: string },
): Promise<AuthSession> {
  const { data } = await api.post<AuthSession>(`/api/v1/auth/${role}/login`, payload);
  return data;
}

export async function changeCustomerPassword(payload: {
  current_password: string;
  new_password: string;
}, temporaryAccessToken: string): Promise<AuthSession> {
  const { data } = await api.post<AuthSession>(
    "/api/v1/auth/password/change",
    payload,
    { headers: { Authorization: `Bearer ${temporaryAccessToken}` } },
  );
  return data;
}

export async function requestCustomerPasswordReset(email: string): Promise<{ message: string }> {
  const { data } = await api.post<{ message: string }>("/api/v1/auth/password/reset/request", { email });
  return data;
}

export async function confirmCustomerPasswordReset(payload: {
  token: string;
  new_password: string;
}): Promise<AuthSession> {
  const { data } = await api.post<AuthSession>("/api/v1/auth/password/reset/confirm", payload);
  return data;
}

export async function fetchAddresses(): Promise<Address[]> {
  const { data } = await api.get<Address[]>("/api/v1/auth/addresses");
  return data;
}

export async function fetchCustomerProfile(): Promise<User> {
  const { data } = await api.get<User>("/api/v1/auth/me");
  return data;
}

export async function updateCustomerProfile(fullName: string): Promise<User> {
  const { data } = await api.patch<User>("/api/v1/auth/me", { full_name: fullName });
  return data;
}

export async function createAddress(payload: AddressWrite): Promise<Address> {
  const { data } = await api.post<Address>("/api/v1/auth/addresses", payload);
  return data;
}

export async function updateAddress(addressId: number, payload: AddressWrite): Promise<Address> {
  const { data } = await api.patch<Address>(`/api/v1/auth/addresses/${addressId}`, payload);
  return data;
}

export async function deleteAddress(addressId: number): Promise<void> {
  await api.delete(`/api/v1/auth/addresses/${addressId}`);
}

export async function fetchWishlist(): Promise<Product[]> {
  const { data } = await api.get<Product[]>("/api/v1/wishlist");
  return data;
}

export async function addWishlistItem(productId: number): Promise<Product> {
  const { data } = await api.put<Product>(`/api/v1/wishlist/items/${productId}`);
  return data;
}

export async function removeWishlistItem(productId: number): Promise<void> {
  await api.delete(`/api/v1/wishlist/items/${productId}`);
}

export async function fetchMyReviews(): Promise<ProductReview[]> {
  const { data } = await api.get<ProductReview[]>("/api/v1/reviews/mine");
  return data;
}

export async function submitProductReview(payload: {
  order_item_id: number;
  rating: number;
  body: string;
}): Promise<ProductReview> {
  const { data } = await api.post<ProductReview>("/api/v1/reviews", payload);
  return data;
}

export async function fetchProductReviews(productId: number): Promise<ProductReviewSummary> {
  const { data } = await api.get<ProductReviewSummary>(`/api/v1/products/${productId}/reviews`);
  return data;
}

export async function fetchAdminReviews(status?: "pending" | "approved" | "rejected"): Promise<ProductReview[]> {
  const { data } = await api.get<ProductReview[]>("/api/v1/admin/reviews", {
    params: { review_status: status },
  });
  return data;
}

export async function moderateProductReview(
  reviewId: number,
  status: "approved" | "rejected",
): Promise<ProductReview> {
  const { data } = await api.patch<ProductReview>(`/api/v1/admin/reviews/${reviewId}`, { status });
  return data;
}

export async function fetchCustomerNotifications(): Promise<CustomerNotification[]> {
  const { data } = await api.get<CustomerNotification[]>("/api/v1/notifications");
  return data;
}

export async function markCustomerNotificationRead(notificationId: number): Promise<CustomerNotification> {
  const { data } = await api.patch<CustomerNotification>(`/api/v1/notifications/${notificationId}/read`);
  return data;
}

export async function fetchNotificationPreferences(): Promise<NotificationPreference> {
  const { data } = await api.get<NotificationPreference>("/api/v1/notifications/preferences");
  return data;
}

export async function saveNotificationPreferences(
  preference: NotificationPreference,
): Promise<NotificationPreference> {
  const { data } = await api.put<NotificationPreference>("/api/v1/notifications/preferences", preference);
  return data;
}

export async function setCartItem(productId: number, quantity: number): Promise<void> {
  await api.put(`/api/v1/cart/items/${productId}`, { quantity });
}

export async function removeCartItem(productId: number): Promise<void> {
  await api.delete(`/api/v1/cart/items/${productId}`);
}

export async function clearCart(): Promise<void> {
  await api.delete("/api/v1/cart");
}

export async function fetchCart(): Promise<Array<{ product_id: number; slug: string; quantity: number }>> {
  const { data } = await api.get<{
    items: Array<{ product_id: number; slug: string; quantity: number }>;
  }>("/api/v1/cart");
  return data.items;
}

export async function placeCashOrder(payload: {
  address_id: number;
  pincode: string;
}, idempotencyKey: string, couponCode?: string): Promise<Order> {
  const { data } = await api.post<{ order: Order }>("/api/v1/checkout", {
    ...payload,
    payment_method: "cod",
    idempotency_key: idempotencyKey,
    coupon_code: couponCode,
  });
  return data.order;
}

export async function applyCheckoutCoupon(code: string): Promise<CouponApplication> {
  const { data } = await api.post<CouponApplication>("/api/v1/checkout/coupon", { code });
  return data;
}

export async function fetchOrders(): Promise<Order[]> {
  const { data } = await api.get<Order[]>("/api/v1/orders");
  return data;
}

export async function fetchOrderTimeline(orderId: number): Promise<OrderTimelineEntry[]> {
  const { data } = await api.get<OrderTimelineEntry[]>(`/api/v1/orders/${orderId}/timeline`);
  return data;
}

export async function cancelOrder(orderId: number): Promise<Order> {
  const { data } = await api.post<Order>(`/api/v1/orders/${orderId}/cancel`);
  return data;
}

export async function reorderOrder(orderId: number): Promise<{
  cart: {
    items: Array<{
      product_id: number;
      name: string;
      slug: string;
      image_url: string;
      unit_label: string;
      unit_price_paise: number;
      quantity: number;
      line_total_paise: number;
    }>;
    subtotal_paise: number;
  };
  unavailable_products: string[];
}> {
  const { data } = await api.post(`/api/v1/orders/${orderId}/reorder`);
  return data;
}

export async function fetchProductRecommendations(productId: number): Promise<ProductRecommendations> {
  const { data } = await api.get<ProductRecommendations>(
    `/api/v1/products/${productId}/recommendations`,
  );
  return data;
}

export async function fetchAdminDashboard(): Promise<AdminDashboard> {
  const { data } = await api.get<AdminDashboard>("/api/v1/admin/dashboard");
  return data;
}

export async function fetchAdminSalesReport(days = 30): Promise<AdminSalesReportDay[]> {
  const { data } = await api.get<AdminSalesReportDay[]>("/api/v1/admin/reports/sales", {
    params: { days },
  });
  return data;
}

export async function fetchAdminOrders(): Promise<Order[]> {
  const { data } = await api.get<Order[]>("/api/v1/admin/orders");
  return data;
}

export async function setAdminOrderStatus(
  orderId: number,
  status: string,
  note = "",
): Promise<Order> {
  const { data } = await api.patch<Order>(`/api/v1/admin/orders/${orderId}/status`, {
    status,
    note,
  });
  return data;
}

export async function fetchAdminPincodes(): Promise<AdminPincode[]> {
  const { data } = await api.get<AdminPincode[]>("/api/v1/admin/pincodes");
  return data;
}

export async function saveAdminPincode(payload: AdminPincode): Promise<AdminPincode> {
  const { data } = await api.put<AdminPincode>(
    `/api/v1/admin/pincodes/${payload.pincode}`,
    payload,
  );
  return data;
}

export async function deleteAdminPincode(pincode: string): Promise<void> {
  await api.delete(`/api/v1/admin/pincodes/${pincode}`);
}

export async function fetchAdminCoupons(): Promise<AdminCoupon[]> {
  const { data } = await api.get<AdminCoupon[]>("/api/v1/admin/coupons");
  return data;
}

export async function saveAdminCoupon(
  payload: AdminCouponWrite,
  couponId?: number,
): Promise<AdminCoupon> {
  const { data } = couponId
    ? await api.patch<AdminCoupon>(`/api/v1/admin/coupons/${couponId}`, payload)
    : await api.post<AdminCoupon>("/api/v1/admin/coupons", payload);
  return data;
}

export async function deleteAdminCoupon(couponId: number): Promise<void> {
  await api.delete(`/api/v1/admin/coupons/${couponId}`);
}

export async function fetchAdminInventory(): Promise<InventoryRecord[]> {
  const { data } = await api.get<InventoryRecord[]>("/api/v1/admin/inventory");
  return data;
}

export async function adjustInventory(
  productId: number,
  quantityDelta: number,
  reason: string,
): Promise<InventoryRecord> {
  const { data } = await api.post<InventoryRecord>(
    `/api/v1/admin/inventory/${productId}/adjust`,
    { quantity_delta: quantityDelta, reason },
  );
  return data;
}

export async function fetchAdminCustomers(): Promise<CustomerRecord[]> {
  const { data } = await api.get<CustomerRecord[]>("/api/v1/admin/customers");
  return data;
}

export interface AdminStaffWrite {
  email?: string;
  full_name: string;
  password: string;
  phone: string | null;
  role: "staff" | "delivery";
}

export async function fetchAdminStaff(): Promise<User[]> {
  const { data } = await api.get<User[]>("/api/v1/admin/staff");
  return data;
}

export async function createAdminStaff(payload: AdminStaffWrite): Promise<User> {
  const { data } = await api.post<User>("/api/v1/admin/staff", payload);
  return data;
}

export async function updateAdminStaff(
  staffId: number,
  payload: { full_name?: string; phone?: string | null; is_active?: boolean },
): Promise<User> {
  const { data } = await api.patch<User>(`/api/v1/admin/staff/${staffId}`, payload);
  return data;
}

export async function resetAdminStaffPassword(staffId: number, password: string): Promise<User> {
  const { data } = await api.post<User>(`/api/v1/admin/staff/${staffId}/password-reset`, { password });
  return data;
}

export async function updateAdminCustomer(customerId: number, isActive: boolean): Promise<CustomerRecord> {
  const { data } = await api.patch<CustomerRecord>(`/api/v1/admin/customers/${customerId}`, {
    is_active: isActive,
  });
  return data;
}

export async function assignDelivery(orderId: number, partnerUserId: number): Promise<DeliveryAssignment> {
  const { data } = await api.post<DeliveryAssignment>(
    `/api/v1/admin/orders/${orderId}/assign-delivery`,
    { partner_user_id: partnerUserId },
  );
  return data;
}

export async function fetchDeliveryAssignments(): Promise<DeliveryAssignment[]> {
  const { data } = await api.get<DeliveryAssignment[]>("/api/v1/delivery/assignments");
  return data;
}

export async function updateDeliveryStatus(
  deliveryId: number,
  status: "accepted" | "picked_up" | "out_for_delivery" | "delivered" | "failed",
  note = "",
  options: { cod_collected?: boolean; failure_reason?: string } = {},
): Promise<DeliveryAssignment> {
  const { data } = await api.patch<DeliveryAssignment>(
    `/api/v1/delivery/assignments/${deliveryId}/status`,
    { status, note, ...options },
  );
  return data;
}
