export interface Category {
  id: number;
  name: string;
  slug: string;
  description: string;
  image_url: string;
  image_alt: string;
  sort_order: number;
  is_active: boolean;
}

export interface Subcategory {
  id: number;
  category_id: number;
  name: string;
  slug: string;
  image_url: string;
  image_alt: string;
  sort_order: number;
  is_active: boolean;
}

export interface Product {
  id: number;
  name: string;
  slug: string;
  description: string;
  image_url: string;
  subcategory: string;
  subcategory_id: number | null;
  subcategory_image_url: string;
  subcategory_image_alt: string;
  variation_group: string;
  price_paise: number;
  compare_at_price_paise?: number | null;
  unit_label: string;
  available_quantity: number;
  is_active: boolean;
  sort_order: number;
  images: ProductImage[];
  category: Category;
}

export interface ProductList {
  items: Product[];
  total: number;
}

export interface Offer {
  code: string;
  description: string;
  discount_type: "percentage" | "fixed";
  discount_value: number;
  max_discount_paise: number | null;
  minimum_order_paise: number;
  expires_at: string | null;
}

export interface ProductImage {
  id: number;
  image_url: string;
  alt_text: string;
  sort_order: number;
}

export interface ProductDetail extends Product {
  variations: Product[];
}

export interface ProductWrite {
  category_id: number;
  subcategory_id: number | null;
  name: string;
  slug: string;
  description: string;
  image_url: string;
  subcategory: string;
  variation_group: string;
  price_paise: number;
  compare_at_price_paise?: number | null;
  unit_label: string;
  is_active: boolean;
  sort_order: number;
}

export interface Serviceability {
  pincode: string;
  serviceable: boolean;
  area?: string | null;
  delivery_fee_paise?: number | null;
  minimum_order_paise?: number | null;
  free_delivery_threshold_paise?: number | null;
  estimated_delivery_minutes?: number | null;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  role: string;
  is_active?: boolean;
  must_change_password?: boolean;
}

export interface AuthSession {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Address {
  id: number;
  label: string;
  recipient_name: string;
  phone: string;
  line1: string;
  line2: string;
  landmark: string;
  pincode: string;
}

export type AddressWrite = Omit<Address, "id">;

export interface Order {
  id: number;
  order_number: string;
  status: string;
  payment_method: string;
  payment_status: string;
  pincode: string;
  delivery_recipient_name: string;
  delivery_phone: string;
  delivery_line1: string;
  delivery_line2: string;
  delivery_landmark: string;
  delivery_area_snapshot?: string;
  estimated_delivery_minutes?: number | null;
  subtotal_paise: number;
  delivery_fee_paise: number;
  discount_paise: number;
  total_paise: number;
  delivery_slot: string;
  created_at: string;
  delivery_partner_id?: number | null;
  delivery_partner_name?: string | null;
  delivery_partner_phone?: string | null;
  delivery_assignment_status?: string | null;
  items: Array<{
    id: number;
    product_id: number;
    product_name: string;
    variant_label: string;
    quantity: number;
    unit_price_paise: number;
    line_total_paise: number;
  }>;
}

export interface ProductReview {
  id: number;
  product_id: number;
  product_name: string;
  order_item_id: number;
  rating: number;
  body: string;
  status: "pending" | "approved" | "rejected";
  created_at: string;
  reviewer: string;
}

export interface PublicProductReview {
  id: number;
  rating: number;
  body: string;
  created_at: string;
  reviewer: string;
}

export interface ProductReviewSummary {
  average_rating: number | null;
  review_count: number;
  reviews: PublicProductReview[];
}

export interface CustomerNotification {
  id: number;
  event_type: string;
  title: string;
  body: string;
  created_at: string;
  read_at: string | null;
}

export interface NotificationPreference {
  promotional_offers_enabled: boolean;
}

export interface ProductRecommendations {
  related_products: Product[];
  frequently_bought_together: Product[];
  popular_products: Product[];
}

export interface OrderTimelineEntry {
  status: string;
  note: string;
  created_at: string;
}

export interface AdminDashboard {
  products: number;
  customers: number;
  open_orders: number;
  low_stock: number;
  total_orders: number;
  total_revenue_paise: number;
  today_orders: number;
  today_revenue_paise: number;
  pending_orders: number;
  completed_orders: number;
  confirmed_orders: number;
  processing_orders: number;
  out_for_delivery_orders: number;
  delivered_orders: number;
  cancelled_orders: number;
}

export interface AdminSalesReportDay {
  date: string;
  total_orders: number;
  paid_orders: number;
  revenue_paise: number;
}

export interface AdminPincode {
  pincode: string;
  area: string;
  city: string;
  state: string;
  is_serviceable: boolean;
  delivery_fee_paise: number;
  free_delivery_threshold_paise: number | null;
  estimated_delivery_minutes: number | null;
}

export interface AdminCoupon {
  id: number;
  code: string;
  description: string;
  discount_type: "percentage" | "fixed";
  discount_value: number;
  max_discount_paise: number | null;
  minimum_order_paise: number;
  starts_at: string | null;
  expires_at: string | null;
  usage_limit: number | null;
  usage_count: number;
  is_active: boolean;
  created_at: string;
}

export interface CouponApplication {
  code: string;
  description: string;
  subtotal_paise: number;
  discount_paise: number;
}

export interface InventoryRecord {
  product_id: number;
  product_name: string;
  on_hand: number;
  reserved: number;
  available: number;
  low_stock_threshold: number;
}

export type CustomerRecord = User;

export interface DeliveryAssignment {
  id: number;
  order_id: number;
  partner_user_id: number | null;
  status: string;
  assigned_at: string | null;
  delivered_at: string | null;
  order: Order;
}
