import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  adjustInventory,
  assignDelivery,
  createAdminStaff,
  deactivateAdminProduct,
  deleteAdminCoupon,
  deleteAdminPincode,
  deleteAdminProductImage,
  saveAdminCategory,
  saveAdminCoupon,
  saveAdminSubcategory,
  fetchAdminCategories,
  fetchAdminSubcategories,
  fetchAdminProductImages,
  fetchAdminProducts,
  fetchAdminStaff,
  fetchAdminCustomers,
  fetchAdminCoupons,
  fetchAdminDashboard,
  fetchAdminInventory,
  fetchAdminSalesReport,
  fetchAdminOrders,
  fetchAdminPincodes,
  fetchAdminReviews,
  saveAdminPincode,
  saveAdminProduct,
  saveAdminProductImage,
  setAdminOrderStatus,
  moderateProductReview,
  uploadAdminCategoryImage,
  uploadAdminSubcategoryImage,
  uploadAdminProductImage,
  resetAdminStaffPassword,
  updateAdminCustomer,
  updateAdminStaff,
} from "./api";
import PortalLogin from "./PortalLogin";
import { categoryImageAltFor, categoryImageFor, categoryImageUrlFor } from "./categoryImages";
import { productDiscountPercent } from "./productPricing";
import { clearSession, readStoredUser } from "./session";
import type { AdminCoupon, AdminPincode, Category, Product, ProductReview, ProductWrite, Subcategory, User } from "./types";
import type { AdminCouponWrite, AdminStaffWrite, CategoryWrite, SubcategoryWrite } from "./api";

type AdminTab = "overview" | "categories" | "products" | "orders" | "areas" | "coupons" | "reviews" | "inventory" | "customers" | "sales" | "team";

const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(paise / 100);

const emptyArea: AdminPincode = {
  pincode: "",
  area: "",
  city: "Bengaluru",
  state: "Karnataka",
  is_serviceable: true,
  delivery_fee_paise: 0,
  free_delivery_threshold_paise: null,
  estimated_delivery_minutes: null,
};

const emptyCoupon: AdminCouponWrite = {
  code: "",
  description: "",
  discount_type: "percentage",
  discount_value: 10,
  max_discount_paise: null,
  minimum_order_paise: 0,
  starts_at: null,
  expires_at: null,
  usage_limit: null,
  is_active: true,
};

const dateTimeLocalValue = (value: string | null) =>
  value ? new Date(value).toISOString().slice(0, 16) : "";

const dateTimeIsoValue = (value: string) =>
  value ? new Date(value).toISOString() : null;

const emptyProduct: ProductWrite = {
  category_id: 0,
  subcategory_id: null,
  name: "",
  slug: "",
  description: "",
  image_url: "",
  subcategory: "",
  variation_group: "",
  price_paise: 0,
  compare_at_price_paise: null,
  unit_label: "500 g",
  is_active: false,
  sort_order: 0,
};

const emptyCategory: CategoryWrite = {
  name: "",
  slug: "",
  description: "",
  image_url: "",
  image_alt: "",
  sort_order: 0,
  is_active: true,
};

const emptySubcategory: SubcategoryWrite = {
  category_id: 0,
  name: "",
  slug: "",
  image_url: "",
  image_alt: "",
  sort_order: 0,
  is_active: true,
};

const emptyStaff: AdminStaffWrite = {
  full_name: "",
  password: "",
  phone: null,
  role: "delivery",
};

function nextOrderStatuses(
  status: string,
  method: string,
  paymentStatus: string,
  hasDeliveryAssignment: boolean,
): string[] {
  if (status === "confirmed") {
    return [
      ...(method !== "razorpay" || paymentStatus === "paid" ? ["preparing"] : []),
      ...(method === "cod" && paymentStatus === "pending" ? ["cancelled"] : []),
    ];
  }
  if (status === "preparing") return ["ready_for_pickup", ...(method === "cod" ? ["cancelled"] : [])];
  if (status === "ready_for_pickup") {
    return [...(!hasDeliveryAssignment ? ["out_for_delivery"] : []), ...(method === "cod" ? ["cancelled"] : [])];
  }
  if (status === "out_for_delivery" && !hasDeliveryAssignment) return ["delivered"];
  return [];
}

function orderStatusActionLabel(status: string): string {
  if (status === "preparing") return "Mark preparing";
  if (status === "ready_for_pickup") return "Ready for pickup";
  if (status === "out_for_delivery") return "Mark out for delivery";
  if (status === "delivered") return "Mark delivered";
  return status.replace(/_/g, " ");
}

export default function AdminDashboard() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [user, setUser] = useState<User | null>(readStoredUser);
  const [tab, setTab] = useState<AdminTab>("overview");
  const [salesDays, setSalesDays] = useState(30);
  const [areaDraft, setAreaDraft] = useState<AdminPincode>(emptyArea);
  const [couponDraft, setCouponDraft] = useState<AdminCouponWrite>(emptyCoupon);
  const [editingCouponId, setEditingCouponId] = useState<number | null>(null);
  const [categoryDraft, setCategoryDraft] = useState<CategoryWrite>(emptyCategory);
  const [editingCategoryId, setEditingCategoryId] = useState<number | null>(null);
  const [categoryImageFile, setCategoryImageFile] = useState<File | null>(null);
  const [subcategoryDraft, setSubcategoryDraft] = useState<SubcategoryWrite>(emptySubcategory);
  const [editingSubcategoryId, setEditingSubcategoryId] = useState<number | null>(null);
  const [subcategoryImageFile, setSubcategoryImageFile] = useState<File | null>(null);
  const [subcategoryCategoryId, setSubcategoryCategoryId] = useState<number>(0);
  const [productDraft, setProductDraft] = useState<ProductWrite>(emptyProduct);
  const [editingProductId, setEditingProductId] = useState<number | null>(null);
  const [imageDraft, setImageDraft] = useState({
    image_url: "",
    alt_text: "",
    sort_order: 0,
    set_primary: true,
  });
  const couponChange = useMutation({
    mutationFn: () => saveAdminCoupon(
      {
        ...couponDraft,
        code: couponDraft.code.trim().toUpperCase(),
        starts_at: couponDraft.starts_at ? dateTimeIsoValue(couponDraft.starts_at) : null,
        expires_at: couponDraft.expires_at ? dateTimeIsoValue(couponDraft.expires_at) : null,
      },
      editingCouponId ?? undefined,
    ),
    onSuccess: () => {
      setActionMessage("Coupon saved.");
      setCouponDraft(emptyCoupon);
      setEditingCouponId(null);
      void queryClient.invalidateQueries({ queryKey: ["admin-coupons"] });
    },
  });
  const couponRemove = useMutation({
    mutationFn: deleteAdminCoupon,
    onSuccess: () => {
      setActionMessage("Coupon deleted.");
      void queryClient.invalidateQueries({ queryKey: ["admin-coupons"] });
    },
  });
  const reviewModeration = useMutation({
    mutationFn: ({ reviewId, status }: { reviewId: number; status: "approved" | "rejected" }) =>
      moderateProductReview(reviewId, status),
    onSuccess: (_review, variables) => {
      setActionMessage(`Review ${variables.status}.`);
      void queryClient.invalidateQueries({ queryKey: ["admin-reviews"] });
    },
  });
  const editCoupon = (coupon: AdminCoupon) => {
    setCouponDraft({
      code: coupon.code,
      description: coupon.description,
      discount_type: coupon.discount_type,
      discount_value: coupon.discount_value,
      max_discount_paise: coupon.max_discount_paise,
      minimum_order_paise: coupon.minimum_order_paise,
      starts_at: dateTimeLocalValue(coupon.starts_at),
      expires_at: dateTimeLocalValue(coupon.expires_at),
      usage_limit: coupon.usage_limit,
      is_active: coupon.is_active,
    });
    setEditingCouponId(coupon.id);
    setTab("coupons");
  };
  const submitCoupon = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setActionMessage("");
    couponChange.mutate();
  };
  const [editingImageId, setEditingImageId] = useState<number | null>(null);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [deltas, setDeltas] = useState<Record<number, string>>({});
  const [partnerIds, setPartnerIds] = useState<Record<number, string>>({});
  const [staffDraft, setStaffDraft] = useState<AdminStaffWrite>(emptyStaff);
  const [staffPhoneDrafts, setStaffPhoneDrafts] = useState<Record<number, string>>({});
  const [actionMessage, setActionMessage] = useState("");
  const queryClient = useQueryClient();
  const authorized = user?.role === "admin";
  const isAdmin = authorized;

  useEffect(() => {
    if (isAdmin && pathname === "/admin/login") {
      navigate("/admin", { replace: true });
    }
  }, [isAdmin, navigate, pathname]);

  const dashboard = useQuery({ queryKey: ["admin-dashboard"], queryFn: fetchAdminDashboard, enabled: authorized, refetchInterval: authorized ? 30_000 : false });
  const salesReport = useQuery({
    queryKey: ["admin-sales-report", salesDays],
    queryFn: () => fetchAdminSalesReport(salesDays),
    enabled: isAdmin,
  });
  const orders = useQuery({ queryKey: ["admin-orders"], queryFn: fetchAdminOrders, enabled: authorized, refetchInterval: authorized ? 30_000 : false });
  const areas = useQuery({ queryKey: ["admin-pincodes"], queryFn: fetchAdminPincodes, enabled: authorized });
  const coupons = useQuery({ queryKey: ["admin-coupons"], queryFn: fetchAdminCoupons, enabled: isAdmin });
  const reviews = useQuery({ queryKey: ["admin-reviews"], queryFn: () => fetchAdminReviews(), enabled: isAdmin });
  const inventory = useQuery({ queryKey: ["admin-inventory"], queryFn: fetchAdminInventory, enabled: authorized });
  const customers = useQuery({ queryKey: ["admin-customers"], queryFn: fetchAdminCustomers, enabled: authorized });
  const staff = useQuery({ queryKey: ["admin-staff"], queryFn: fetchAdminStaff, enabled: isAdmin });
  const products = useQuery({ queryKey: ["admin-products"], queryFn: fetchAdminProducts, enabled: authorized });
  const categories = useQuery({ queryKey: ["admin-categories"], queryFn: fetchAdminCategories, enabled: authorized });
  const subcategories = useQuery({
    queryKey: ["admin-subcategories"],
    queryFn: () => fetchAdminSubcategories(),
    enabled: authorized,
  });
  const productImages = useQuery({
    queryKey: ["admin-product-images", editingProductId],
    queryFn: () => fetchAdminProductImages(editingProductId as number),
    enabled: authorized && editingProductId !== null,
  });

  const refreshAdminData = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-sales-report"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-orders"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-pincodes"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-coupons"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-inventory"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-customers"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-staff"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-products"] });
    void queryClient.invalidateQueries({ queryKey: ["products"] });
  };
  const statusChange = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) => setAdminOrderStatus(id, status),
    onSuccess: (_, variables) => {
      setActionMessage(`Order status updated to ${variables.status.replace(/_/g, " ")}.`);
      refreshAdminData();
    },
  });
  const productChange = useMutation({
    mutationFn: ({ payload, productId }: { payload: ProductWrite; productId?: number }) =>
      saveAdminProduct(payload, productId),
    onSuccess: () => {
      setActionMessage(editingProductId === null ? "Product added." : "Product updated.");
      setProductDraft({ ...emptyProduct, category_id: categories.data?.[0]?.id ?? 0 });
      setEditingProductId(null);
      refreshAdminData();
    },
  });
  const productRemove = useMutation({
    mutationFn: deactivateAdminProduct,
    onSuccess: (_, productId) => {
      setActionMessage("Product removed from the storefront. Existing orders are preserved.");
      if (editingProductId === productId) {
        setEditingProductId(null);
        setProductDraft({ ...emptyProduct, category_id: categories.data?.[0]?.id ?? 0 });
      }
      refreshAdminData();
    },
  });
  const categoryChange = useMutation({
    mutationFn: () => saveAdminCategory(categoryDraft, editingCategoryId ?? undefined),
    onSuccess: () => {
      setActionMessage("Category saved.");
      setCategoryDraft(emptyCategory);
      setEditingCategoryId(null);
      void queryClient.invalidateQueries({ queryKey: ["admin-categories"] });
      void queryClient.invalidateQueries({ queryKey: ["categories"] });
    },
  });
  const categoryImageUpload = useMutation({
    mutationFn: () => uploadAdminCategoryImage(editingCategoryId as number, categoryImageFile as File, categoryDraft.image_alt),
    onSuccess: () => {
      setActionMessage("Category image uploaded.");
      setCategoryImageFile(null);
      void queryClient.invalidateQueries({ queryKey: ["admin-categories"] });
      void queryClient.invalidateQueries({ queryKey: ["categories"] });
    },
  });
  const subcategoryChange = useMutation({
    mutationFn: () => saveAdminSubcategory(subcategoryDraft, editingSubcategoryId ?? undefined),
    onSuccess: () => {
      setActionMessage("Subcategory saved.");
      setSubcategoryDraft({ ...emptySubcategory, category_id: subcategoryCategoryId });
      setEditingSubcategoryId(null);
      void queryClient.invalidateQueries({ queryKey: ["admin-subcategories"] });
      void queryClient.invalidateQueries({ queryKey: ["subcategories"] });
      void queryClient.invalidateQueries({ queryKey: ["products"] });
    },
  });
  const subcategoryImageUpload = useMutation({
    mutationFn: () => uploadAdminSubcategoryImage(
      editingSubcategoryId as number,
      subcategoryImageFile as File,
      subcategoryDraft.image_alt,
    ),
    onSuccess: () => {
      setActionMessage("Subcategory image uploaded.");
      setSubcategoryImageFile(null);
      void queryClient.invalidateQueries({ queryKey: ["admin-subcategories"] });
      void queryClient.invalidateQueries({ queryKey: ["subcategories"] });
    },
  });
  const imageChange = useMutation({
    mutationFn: () => saveAdminProductImage(
      editingProductId as number,
      imageDraft,
      editingImageId ?? undefined,
    ),
    onSuccess: () => {
      setActionMessage("Product image saved.");
      setImageDraft({ image_url: "", alt_text: "", sort_order: 0, set_primary: true });
      setEditingImageId(null);
      void productImages.refetch();
      refreshAdminData();
    },
  });
  const imageUpload = useMutation({
    mutationFn: () => uploadAdminProductImage(
      editingProductId as number,
      uploadFile as File,
      imageDraft,
    ),
    onSuccess: () => {
      setActionMessage("Product image uploaded.");
      setUploadFile(null);
      setImageDraft({ image_url: "", alt_text: "", sort_order: 0, set_primary: true });
      void productImages.refetch();
      refreshAdminData();
    },
  });
  const imageRemove = useMutation({
    mutationFn: (imageId: number) => deleteAdminProductImage(editingProductId as number, imageId),
    onSuccess: () => {
      setActionMessage("Product image deleted.");
      void productImages.refetch();
      refreshAdminData();
    },
  });
  const saveArea = useMutation({
    mutationFn: saveAdminPincode,
    onSuccess: () => {
      setActionMessage("Delivery area saved.");
      setAreaDraft(emptyArea);
      refreshAdminData();
    },
  });
  const removeArea = useMutation({
    mutationFn: deleteAdminPincode,
    onSuccess: () => {
      setActionMessage("Delivery area deleted.");
      refreshAdminData();
    },
  });
  const stockChange = useMutation({
    mutationFn: ({ productId, delta }: { productId: number; delta: number }) =>
      adjustInventory(productId, delta, "Admin dashboard adjustment"),
    onSuccess: () => {
      setActionMessage("Inventory updated.");
      refreshAdminData();
    },
  });
  const deliveryAssignment = useMutation({
    mutationFn: ({ orderId, partnerId }: { orderId: number; partnerId: number }) =>
      assignDelivery(orderId, partnerId),
    onSuccess: (_, variables) => {
      const partner = staff.data?.find((member) => member.id === variables.partnerId);
      setActionMessage(partner ? `Delivery assigned to ${partner.full_name}.` : "Delivery assignment saved.");
      refreshAdminData();
    },
  });
  const staffChange = useMutation({
    mutationFn: (payload: AdminStaffWrite) => createAdminStaff(payload),
    onSuccess: () => {
      setActionMessage("Team member created.");
      setStaffDraft(emptyStaff);
      void queryClient.invalidateQueries({ queryKey: ["admin-staff"] });
    },
  });
  const staffStatusChange = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      updateAdminStaff(id, { is_active: isActive }),
    onSuccess: () => {
      setActionMessage("Team account status updated.");
      void queryClient.invalidateQueries({ queryKey: ["admin-staff"] });
    },
  });
  const staffPhoneChange = useMutation({
    mutationFn: ({ id, phone }: { id: number; phone: string }) =>
      updateAdminStaff(id, { phone }),
    onSuccess: (member) => {
      setStaffPhoneDrafts((current) => ({ ...current, [member.id]: member.phone ?? "" }));
      setActionMessage("Team phone number updated.");
      void queryClient.invalidateQueries({ queryKey: ["admin-staff"] });
    },
  });
  const staffPasswordReset = useMutation({
    mutationFn: ({ id, password }: { id: number; password: string }) =>
      resetAdminStaffPassword(id, password),
    onSuccess: () => {
      setActionMessage("Temporary password reset. The team member must change it at next login.");
      void queryClient.invalidateQueries({ queryKey: ["admin-staff"] });
    },
  });
  const customerStatusChange = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      updateAdminCustomer(id, isActive),
    onSuccess: () => {
      setActionMessage("Customer account status updated.");
      void queryClient.invalidateQueries({ queryKey: ["admin-customers"] });
    },
  });

  if (!authorized) {
    return (
      <main className="portal-page">
        <PortalLogin
          title="Admin login"
          expectedRole="admin"
          onAuthenticated={setUser}
        />
      </main>
    );
  }

  function editArea(area: AdminPincode) {
    setAreaDraft({ ...area });
    setTab("areas");
  }

  function submitArea(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setActionMessage("");
    saveArea.mutate(areaDraft);
  }

  return (
    <main className="portal-page admin-page">
      <header className="portal-heading">
        <div><span className="eyebrow">MEATIFY OPERATIONS</span><h1>Admin dashboard</h1><p>{user.full_name} · {user.role}</p></div>
        <button className="outline-button" onClick={() => { clearSession(); setUser(null); navigate("/admin/login", { replace: true }); }}>Sign out</button>
      </header>
      <nav className="portal-tabs" aria-label="Admin sections">
        {(["overview", "categories", "products", "orders", "areas", ...(isAdmin ? ["coupons" as const, "reviews" as const, "sales" as const] : []), "inventory", "customers", ...(isAdmin ? ["team" as const] : [])] as AdminTab[]).map((item) => (
          <button key={item} className={tab === item ? "active" : ""} onClick={() => { setTab(item); setActionMessage(""); }}>
            {item === "areas" ? "Delivery areas" : item === "sales" ? "Sales reports" : item}
          </button>
        ))}
      </nav>

      {actionMessage && <p className="portal-success" role="status">{actionMessage}</p>}
      {(dashboard.isError || orders.isError || areas.isError || (isAdmin && (coupons.isError || reviews.isError || salesReport.isError)) || inventory.isError || customers.isError || (isAdmin && staff.isError) || products.isError || categories.isError || subcategories.isError) && (
        <p className="portal-error" role="alert">Some operations data could not be loaded. Check access and try again.</p>
      )}
      {statusChange.isError || saveArea.isError || removeArea.isError || couponChange.isError || couponRemove.isError || reviewModeration.isError || stockChange.isError || staffChange.isError || staffStatusChange.isError || staffPasswordReset.isError || customerStatusChange.isError || productChange.isError || productRemove.isError || imageChange.isError || imageUpload.isError || imageRemove.isError || categoryChange.isError || categoryImageUpload.isError || subcategoryChange.isError || subcategoryImageUpload.isError
        ? <p className="portal-error" role="alert">That operation failed. Confirm permissions and values, then retry.</p>
        : null}
      {deliveryAssignment.isError && <p className="portal-error" role="alert">Delivery assignment failed. Confirm the selected delivery account is active and try again.</p>}

      {tab === "overview" && (
        <section className="dashboard-stats" aria-label="Store overview">
          {dashboard.isPending ? <p role="status">Loading dashboard...</p> : dashboard.data && (
            <>
              <article><span>Active products</span><strong>{dashboard.data.products}</strong></article>
              <article><span>Customers</span><strong>{dashboard.data.customers}</strong></article>
              <article><span>Total orders</span><strong>{dashboard.data.total_orders}</strong></article>
              <article><span>Total revenue</span><strong>{money(dashboard.data.total_revenue_paise)}</strong></article>
              <article><span>Today's orders</span><strong>{dashboard.data.today_orders}</strong></article>
              <article><span>Today's revenue</span><strong>{money(dashboard.data.today_revenue_paise)}</strong></article>
              <article><span>Pending orders</span><strong>{dashboard.data.pending_orders}</strong></article>
              <article><span>Completed orders</span><strong>{dashboard.data.completed_orders}</strong></article>
              <article><span>Confirmed</span><strong>{dashboard.data.confirmed_orders ?? 0}</strong></article>
              <article><span>Processing</span><strong>{dashboard.data.processing_orders ?? 0}</strong></article>
              <article><span>Out for delivery</span><strong>{dashboard.data.out_for_delivery_orders ?? 0}</strong></article>
              <article><span>Delivered</span><strong>{dashboard.data.delivered_orders ?? 0}</strong></article>
              <article><span>Cancelled</span><strong>{dashboard.data.cancelled_orders ?? 0}</strong></article>
              <article><span>Open orders</span><strong>{dashboard.data.open_orders}</strong></article>
              <article><span>Low-stock products</span><strong>{dashboard.data.low_stock}</strong></article>
            </>
          )}
        </section>
      )}

      {tab === "categories" && (
        <section className="portal-section">
          <h2>Category and subcategory images</h2>
          <p>Upload approved category-specific photography. Missing approved images stay clearly marked and use a category placeholder.</p>
          {isAdmin && (
            <form className="area-editor product-editor" onSubmit={(event) => {
              event.preventDefault();
              categoryChange.mutate();
            }}>
              <label>Category name<input value={categoryDraft.name} onChange={(event) => setCategoryDraft({ ...categoryDraft, name: event.target.value })} minLength={2} required /></label>
              <label>Slug<input value={categoryDraft.slug} onChange={(event) => setCategoryDraft({ ...categoryDraft, slug: event.target.value.toLowerCase().replace(/[^a-z0-9-]+/g, "-") })} pattern="[a-z0-9]+(?:-[a-z0-9]+)*" required /></label>
              <label>Description<input value={categoryDraft.description} onChange={(event) => setCategoryDraft({ ...categoryDraft, description: event.target.value })} /></label>
              <label>Category image URL<input value={categoryDraft.image_url} onChange={(event) => setCategoryDraft({ ...categoryDraft, image_url: event.target.value })} /></label>
              <label>Image alt text<input value={categoryDraft.image_alt} onChange={(event) => setCategoryDraft({ ...categoryDraft, image_alt: event.target.value })} /></label>
              <label>Display order<input type="number" min="0" value={categoryDraft.sort_order} onChange={(event) => setCategoryDraft({ ...categoryDraft, sort_order: Number(event.target.value) })} /></label>
              <label className="portal-checkbox"><input type="checkbox" checked={categoryDraft.is_active} onChange={(event) => setCategoryDraft({ ...categoryDraft, is_active: event.target.checked })} /> Active</label>
              <div className="portal-row-actions">
                <button className="primary-button" disabled={categoryChange.isPending}>{editingCategoryId ? "Save category" : "Add category"}</button>
                {editingCategoryId && <button className="outline-button" type="button" onClick={() => { setEditingCategoryId(null); setCategoryDraft(emptyCategory); }}>Cancel</button>}
              </div>
            </form>
          )}
          {editingCategoryId !== null && isAdmin && (
            <form className="image-upload-form" onSubmit={(event) => { event.preventDefault(); if (categoryImageFile) categoryImageUpload.mutate(); }}>
              <label>Upload category image (JPEG, PNG or WebP; max 10 MB)
                <input type="file" accept="image/jpeg,image/png,image/webp" required onChange={(event) => setCategoryImageFile(event.target.files?.[0] ?? null)} />
              </label>
              <button className="outline-button" disabled={!categoryImageFile || categoryImageUpload.isPending}>{categoryImageUpload.isPending ? "Uploading..." : "Upload category image"}</button>
            </form>
          )}
          {categories.isPending ? <p role="status">Loading categories...</p> : (
            <div className="visual-category-grid">
              {categories.data?.map((item: Category) => (
                <article className="visual-category-card" key={item.id}>
                  <img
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
                  <div><strong>{item.name}</strong><small>{categoryImageUrlFor(item.slug, item.image_url) !== item.image_url ? "Local category photo shown" : item.is_active ? "Image configured" : "Inactive"}</small></div>
                  {isAdmin && <button className="outline-button" onClick={() => {
                    setCategoryDraft({
                      name: item.name,
                      slug: item.slug,
                      description: item.description,
                      image_url: item.image_url,
                      image_alt: item.image_alt,
                      sort_order: item.sort_order,
                      is_active: item.is_active,
                    });
                    setEditingCategoryId(item.id);
                  }}>Edit</button>}
                </article>
              ))}
            </div>
          )}

          <h3 className="subcat-admin-heading">Subcategories</h3>
          {isAdmin && (
            <form className="area-editor product-editor" onSubmit={(event) => {
              event.preventDefault();
              subcategoryChange.mutate();
            }}>
              <label>Parent category<select value={subcategoryDraft.category_id || ""} onChange={(event) => {
                const category_id = Number(event.target.value);
                setSubcategoryCategoryId(category_id);
                setSubcategoryDraft({ ...subcategoryDraft, category_id });
              }} required>
                <option value="" disabled>Select category</option>
                {categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select></label>
              <label>Name<input value={subcategoryDraft.name} onChange={(event) => setSubcategoryDraft({ ...subcategoryDraft, name: event.target.value })} minLength={2} required /></label>
              <label>Slug<input value={subcategoryDraft.slug} onChange={(event) => setSubcategoryDraft({ ...subcategoryDraft, slug: event.target.value.toLowerCase().replace(/[^a-z0-9-]+/g, "-") })} pattern="[a-z0-9]+(?:-[a-z0-9]+)*" required /></label>
              <label>Image URL<input value={subcategoryDraft.image_url} onChange={(event) => setSubcategoryDraft({ ...subcategoryDraft, image_url: event.target.value })} /></label>
              <label>Image alt text<input value={subcategoryDraft.image_alt} onChange={(event) => setSubcategoryDraft({ ...subcategoryDraft, image_alt: event.target.value })} /></label>
              <label>Display order<input type="number" min="0" value={subcategoryDraft.sort_order} onChange={(event) => setSubcategoryDraft({ ...subcategoryDraft, sort_order: Number(event.target.value) })} /></label>
              <label className="portal-checkbox"><input type="checkbox" checked={subcategoryDraft.is_active} onChange={(event) => setSubcategoryDraft({ ...subcategoryDraft, is_active: event.target.checked })} /> Active</label>
              <div className="portal-row-actions">
                <button className="primary-button" disabled={subcategoryChange.isPending}>{editingSubcategoryId ? "Save subcategory" : "Add subcategory"}</button>
                {editingSubcategoryId && <button className="outline-button" type="button" onClick={() => { setEditingSubcategoryId(null); setSubcategoryDraft({ ...emptySubcategory, category_id: subcategoryCategoryId }); }}>Cancel</button>}
              </div>
            </form>
          )}
          {editingSubcategoryId !== null && isAdmin && (
            <form className="image-upload-form" onSubmit={(event) => { event.preventDefault(); if (subcategoryImageFile) subcategoryImageUpload.mutate(); }}>
              <label>Upload subcategory image (JPEG, PNG or WebP; max 10 MB)
                <input type="file" accept="image/jpeg,image/png,image/webp" required onChange={(event) => setSubcategoryImageFile(event.target.files?.[0] ?? null)} />
              </label>
              <button className="outline-button" disabled={!subcategoryImageFile || subcategoryImageUpload.isPending}>{subcategoryImageUpload.isPending ? "Uploading..." : "Upload subcategory image"}</button>
            </form>
          )}
          {subcategories.isPending ? <p role="status">Loading subcategories...</p> : (
            <div className="visual-category-grid">
              {subcategories.data?.filter((item) => !subcategoryCategoryId || item.category_id === subcategoryCategoryId).map((item: Subcategory) => (
                <article className="visual-category-card" key={item.id}>
                  <img src={item.image_url || "/product-placeholder.svg"} alt={item.image_alt || item.name} loading="lazy" onError={(event) => { event.currentTarget.src = "/product-placeholder.svg"; }} />
                  <div><strong>{item.name}</strong><small>{item.image_alt.toLowerCase().includes("needs approval") || item.image_url.includes("/placeholders/") ? "Placeholder — approved photo needed" : item.is_active ? "Image configured" : "Inactive"}</small></div>
                  {isAdmin && <button className="outline-button" onClick={() => {
                    setSubcategoryDraft({
                      category_id: item.category_id,
                      name: item.name,
                      slug: item.slug,
                      image_url: item.image_url,
                      image_alt: item.image_alt,
                      sort_order: item.sort_order,
                      is_active: item.is_active,
                    });
                    setSubcategoryCategoryId(item.category_id);
                    setEditingSubcategoryId(item.id);
                  }}>Edit</button>}
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {tab === "products" && (
        <section className="portal-section">
          <h2>Product catalog</h2>
          <p>Each row is a sellable size or package. Set an accurate price and image before enabling a SKU.</p>
          {isAdmin && (
            <form className="area-editor product-editor" onSubmit={(event) => {
              event.preventDefault();
              setActionMessage("");
              productChange.mutate({
                payload: productDraft,
                ...(editingProductId !== null ? { productId: editingProductId } : {}),
              });
            }}>
              <label>Category<select value={productDraft.category_id || ""} onChange={(event) => setProductDraft({ ...productDraft, category_id: Number(event.target.value), subcategory_id: null, subcategory: "" })} required>
                <option value="" disabled>Select category</option>
                {categories.data?.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
              </select></label>
              <label>Product name<input value={productDraft.name} onChange={(event) => setProductDraft({ ...productDraft, name: event.target.value })} minLength={2} required /></label>
              <label>SKU slug<input value={productDraft.slug} onChange={(event) => setProductDraft({ ...productDraft, slug: event.target.value.toLowerCase().replace(/[^a-z0-9-]+/g, "-") })} pattern="[a-z0-9]+(?:-[a-z0-9]+)*" required /></label>
              <label>Subcategory<select value={productDraft.subcategory_id ?? ""} onChange={(event) => {
                const selected = subcategories.data?.find((item) => item.id === Number(event.target.value));
                setProductDraft({ ...productDraft, subcategory_id: selected?.id ?? null, subcategory: selected?.name ?? "" });
              }}>
                <option value="">No subcategory</option>
                {subcategories.data?.filter((item) => item.category_id === productDraft.category_id && item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select></label>
              <label>Variation group<input value={productDraft.variation_group} onChange={(event) => setProductDraft({ ...productDraft, variation_group: event.target.value })} placeholder="Same key groups sizes / packages" /></label>
              <label>Weight / package<input value={productDraft.unit_label} onChange={(event) => setProductDraft({ ...productDraft, unit_label: event.target.value })} required /></label>
              <label>Price (paise)<input type="number" min="0" value={productDraft.price_paise} onChange={(event) => setProductDraft({ ...productDraft, price_paise: Number(event.target.value) })} required /></label>
              <label>Compare-at price (paise)<input type="number" min="0" value={productDraft.compare_at_price_paise ?? ""} onChange={(event) => setProductDraft({ ...productDraft, compare_at_price_paise: event.target.value ? Number(event.target.value) : null })} /></label>
              <label>Primary image URL<input type="url" value={productDraft.image_url} onChange={(event) => setProductDraft({ ...productDraft, image_url: event.target.value })} /></label>
              <label>Description<input value={productDraft.description} onChange={(event) => setProductDraft({ ...productDraft, description: event.target.value })} /></label>
              <label>Display order<input type="number" min="0" value={productDraft.sort_order} onChange={(event) => setProductDraft({ ...productDraft, sort_order: Number(event.target.value) })} /></label>
              <label className="portal-checkbox"><input type="checkbox" checked={productDraft.is_active} onChange={(event) => setProductDraft({ ...productDraft, is_active: event.target.checked })} /> Active for customers</label>
              <div className="portal-row-actions">
                <button className="primary-button" disabled={productChange.isPending || !productDraft.category_id}>{productChange.isPending ? "Saving..." : editingProductId ? "Save product" : "Add product"}</button>
                {editingProductId !== null && <button className="outline-button" type="button" onClick={() => { setEditingProductId(null); setProductDraft({ ...emptyProduct, category_id: categories.data?.[0]?.id ?? 0 }); }}>Cancel edit</button>}
              </div>
            </form>
          )}
          {editingProductId !== null && (
            <section className="product-image-editor" aria-label="Product image manager">
              <h3>Product image gallery</h3>
              <p>Use only verified raw-product or matching package imagery. URLs update customer and cart displays immediately.</p>
              <form className="area-editor" onSubmit={(event) => {
                event.preventDefault();
                setActionMessage("");
                imageChange.mutate();
              }}>
                <label>Image URL<input type="url" value={imageDraft.image_url} onChange={(event) => setImageDraft({ ...imageDraft, image_url: event.target.value })} required /></label>
                <label>Alt text<input value={imageDraft.alt_text} onChange={(event) => setImageDraft({ ...imageDraft, alt_text: event.target.value })} maxLength={160} /></label>
                <label>Display order<input type="number" min="0" value={imageDraft.sort_order} onChange={(event) => setImageDraft({ ...imageDraft, sort_order: Number(event.target.value) })} /></label>
                <label className="portal-checkbox"><input type="checkbox" checked={imageDraft.set_primary} onChange={(event) => setImageDraft({ ...imageDraft, set_primary: event.target.checked })} /> Set as primary</label>
                <button className="primary-button" disabled={imageChange.isPending}>{editingImageId !== null ? "Save image" : "Add image"}</button>
              </form>
              <form className="image-upload-form" onSubmit={(event) => {
                event.preventDefault();
                if (uploadFile) imageUpload.mutate();
              }}>
                <label>Upload JPEG, PNG or WebP (max 10 MB)
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={(event) => setUploadFile(event.target.files?.[0] ?? null)}
                    required
                  />
                </label>
                <button className="outline-button" disabled={!uploadFile || imageUpload.isPending}>
                  {imageUpload.isPending ? "Uploading..." : "Upload image"}
                </button>
              </form>
              {productImages.isPending ? <p role="status">Loading images...</p> : (
                <div className="portal-table-wrap"><table className="portal-table">
                  <thead><tr><th>Preview</th><th>Image URL / alt text</th><th>Order</th><th>Actions</th></tr></thead>
                  <tbody>{productImages.data?.map((image) => (
                    <tr key={image.id}>
                      <td><img className="admin-image-preview" src={image.image_url} alt="" /></td>
                      <td><strong>{image.image_url}</strong><small>{image.alt_text || "No alt text"}</small></td>
                      <td>{image.sort_order}</td>
                      <td><div className="portal-row-actions">
                        <button className="outline-button" type="button" onClick={() => {
                          setEditingImageId(image.id);
                          setImageDraft({
                            image_url: image.image_url,
                            alt_text: image.alt_text,
                            sort_order: image.sort_order,
                            set_primary: false,
                          });
                        }}>Edit</button>
                        <button className="outline-button" type="button" disabled={imageRemove.isPending} onClick={() => imageRemove.mutate(image.id)}>Delete</button>
                      </div></td>
                    </tr>
                  ))}</tbody>
                </table></div>
              )}
            </section>
          )}
          {products.isPending ? <p role="status">Loading products...</p> : (
            <div className="portal-table-wrap"><table className="portal-table">
              <thead><tr><th>Product / SKU</th><th>Category / group</th><th>Package</th><th>Price</th><th>Stock</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>{products.data?.map((product: Product) => (
                <tr key={product.id}>
                  <td><strong>{product.name}</strong><small>{product.slug}</small></td>
                  <td>{product.category.name}<small>{product.subcategory || "No subcategory"} · {product.variation_group || "Ungrouped"}</small></td>
                  <td>{product.unit_label}</td>
                  <td>
                    {money(product.price_paise)}
                    {productDiscountPercent(product.price_paise, product.compare_at_price_paise) !== null && (
                      <small><del>{money(product.compare_at_price_paise ?? 0)}</del></small>
                    )}
                  </td>
                  <td>{product.available_quantity}</td>
                  <td><span className="status-pill">{product.available_quantity > 0 ? "in stock" : "out of stock"}</span><small>{product.is_active ? "active" : "inactive"}</small></td>
                  <td>{isAdmin && <div className="portal-row-actions">
                    <button className="outline-button" onClick={() => {
                      setProductDraft({
                        category_id: product.category.id,
                        subcategory_id: product.subcategory_id,
                        name: product.name,
                        slug: product.slug,
                        description: product.description,
                        image_url: product.image_url,
                        subcategory: product.subcategory,
                        variation_group: product.variation_group,
                        price_paise: product.price_paise,
                        compare_at_price_paise: product.compare_at_price_paise ?? null,
                        unit_label: product.unit_label,
                        is_active: product.is_active,
                        sort_order: product.sort_order,
                      });
                      setEditingProductId(product.id);
                      setTab("products");
                    }}>Edit</button>
                    {product.is_active && <button
                      className="outline-button"
                      disabled={productRemove.isPending}
                      onClick={() => {
                        if (window.confirm(`Remove ${product.name} from the storefront? Existing order history will be preserved.`)) {
                          productRemove.mutate(product.id);
                        }
                      }}
                    >Remove</button>}
                  </div>}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {tab === "orders" && (
        <section className="portal-section">
          <h2>Order operations</h2>
          {orders.isPending ? <p role="status">Loading orders...</p> : (
            <div className="portal-table-wrap">
              <table className="portal-table">
                <thead><tr><th>Order</th><th>Customer / destination</th><th>Total / payment</th><th>Status actions</th><th>Delivery assignment</th></tr></thead>
                <tbody>
                  {orders.data?.map((order) => (
                    <tr key={order.id}>
                      <td><strong>{order.order_number}</strong><small>{new Date(order.created_at).toLocaleString()}</small></td>
                      <td>{order.delivery_recipient_name}<small>{order.delivery_line1}, {order.pincode}</small></td>
                      <td>{money(order.total_paise)}<small>{order.payment_method} · {order.payment_status}</small></td>
                      <td><span className="status-pill">{order.status.replace(/_/g, " ")}</span><div className="portal-row-actions">
                        {nextOrderStatuses(
                          order.status,
                          order.payment_method,
                          order.payment_status,
                          order.delivery_partner_id != null,
                        ).map((next) => (
                          <button
                            key={next}
                            className="outline-button"
                            disabled={statusChange.isPending}
                            onClick={() => statusChange.mutate({ id: order.id, status: next })}
                          >{orderStatusActionLabel(next)}</button>
                        ))}
                      </div></td>
                      <td>
                        {order.delivery_partner_name && (
                        <p className="delivery-assigned-partner">
                          Assigned to {order.delivery_partner_name}
                          {order.delivery_partner_phone ? ` · ${order.delivery_partner_phone}` : ""}
                        </p>
                        )}
                        {isAdmin && !["cancelled", "delivered", "out_for_delivery"].includes(order.status) && (
                        staff.isPending ? <small>Loading delivery personnel...</small> :
                        staff.isError ? <small role="alert">Delivery personnel could not be loaded.</small> :
                        !staff.data?.some((member) => member.role === "delivery" && member.is_active !== false) ? (
                          <small>No active delivery personnel. Create an account in Team access.</small>
                        ) : (
                        <form className="assign-form" onSubmit={(event) => {
                          event.preventDefault();
                          const partnerId = Number(partnerIds[order.id]);
                          if (Number.isInteger(partnerId) && partnerId > 0) {
                            setActionMessage("");
                            deliveryAssignment.mutate({ orderId: order.id, partnerId });
                          }
                        }}>
                          <select
                            aria-label={`Delivery partner for ${order.order_number}`}
                            value={partnerIds[order.id] ?? (
                              staff.data?.some((member) =>
                                member.id === order.delivery_partner_id
                                && member.role === "delivery"
                                && member.is_active !== false,
                              )
                                ? String(order.delivery_partner_id)
                                : ""
                            )}
                            onChange={(event) => setPartnerIds({ ...partnerIds, [order.id]: event.target.value })}
                            required
                          >
                            <option value="">Select partner</option>
                            {staff.data?.filter((member) => member.role === "delivery" && member.is_active !== false).map((partner) => (
                              <option key={partner.id} value={partner.id}>{partner.full_name} · {partner.phone || "No phone"}</option>
                            ))}
                          </select>
                          <button
                            className="outline-button"
                            disabled={deliveryAssignment.isPending || !partnerIds[order.id] || (
                              Number(partnerIds[order.id]) === order.delivery_partner_id
                            )}
                          >{order.delivery_partner_id ? "Reassign" : "Assign"}</button>
                        </form>
                          )
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {tab === "areas" && (
        <section className="portal-section">
          <h2>Delivery areas</h2>
          {isAdmin && (
            <form className="area-editor" onSubmit={submitArea}>
              <label>PIN code<input value={areaDraft.pincode} onChange={(event) => setAreaDraft({ ...areaDraft, pincode: event.target.value.replace(/\D/g, "").slice(0, 6) })} pattern="[0-9]{6}" required /></label>
              <label>Area<input value={areaDraft.area} onChange={(event) => setAreaDraft({ ...areaDraft, area: event.target.value })} minLength={2} required /></label>
              <label>City<input value={areaDraft.city} onChange={(event) => setAreaDraft({ ...areaDraft, city: event.target.value })} required /></label>
              <label>State<input value={areaDraft.state} onChange={(event) => setAreaDraft({ ...areaDraft, state: event.target.value })} required /></label>
              <label>Delivery fee (paise)<input type="number" min="0" value={areaDraft.delivery_fee_paise} onChange={(event) => setAreaDraft({ ...areaDraft, delivery_fee_paise: Number(event.target.value) })} required /></label>
              <label>Free threshold (paise)<input type="number" min="0" value={areaDraft.free_delivery_threshold_paise ?? ""} onChange={(event) => setAreaDraft({ ...areaDraft, free_delivery_threshold_paise: event.target.value ? Number(event.target.value) : null })} /></label>
              <label>Estimate (minutes)<input type="number" min="1" value={areaDraft.estimated_delivery_minutes ?? ""} onChange={(event) => setAreaDraft({ ...areaDraft, estimated_delivery_minutes: event.target.value ? Number(event.target.value) : null })} /></label>
              <label className="portal-checkbox"><input type="checkbox" checked={areaDraft.is_serviceable} onChange={(event) => setAreaDraft({ ...areaDraft, is_serviceable: event.target.checked })} /> Serviceable</label>
              <div className="portal-row-actions">
                <button className="primary-button" disabled={saveArea.isPending}>{saveArea.isPending ? "Saving..." : areaDraft.area ? "Save area" : "Create area"}</button>
                {areaDraft.area && <button className="outline-button" type="button" onClick={() => setAreaDraft(emptyArea)}>Clear</button>}
              </div>
            </form>
          )}
          {areas.isPending ? <p role="status">Loading delivery areas...</p> : (
            <div className="portal-table-wrap"><table className="portal-table">
              <thead><tr><th>PIN / locality</th><th>Service</th><th>Delivery fee</th><th>Free threshold / estimate</th><th>Actions</th></tr></thead>
              <tbody>{areas.data?.map((area) => (
                <tr key={area.pincode}>
                  <td><strong>{area.pincode}</strong><small>{area.area}, {area.city}</small></td>
                  <td><span className="status-pill">{area.is_serviceable ? "active" : "inactive"}</span></td>
                  <td>{money(area.delivery_fee_paise)}</td>
                  <td>{area.free_delivery_threshold_paise === null ? "—" : money(area.free_delivery_threshold_paise)}<small>{area.estimated_delivery_minutes ? `${area.estimated_delivery_minutes} min` : "No estimate"}</small></td>
                  <td>{isAdmin && <div className="portal-row-actions">
                    <button className="outline-button" onClick={() => editArea(area)}>Edit</button>
                    <button className="outline-button" disabled={removeArea.isPending} onClick={() => {
                      if (window.confirm(`Delete delivery area ${area.pincode}?`)) removeArea.mutate(area.pincode);
                    }}>Delete</button>
                  </div>}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {tab === "coupons" && isAdmin && (
        <section className="portal-section">
          <h2>Coupons</h2>
          <form className="area-editor product-editor" onSubmit={submitCoupon}>
            <label>Code<input value={couponDraft.code} onChange={(event) => setCouponDraft({ ...couponDraft, code: event.target.value.toUpperCase() })} minLength={2} maxLength={40} pattern="[A-Z0-9][A-Z0-9_-]{1,39}" required /></label>
            <label>Description<input value={couponDraft.description} onChange={(event) => setCouponDraft({ ...couponDraft, description: event.target.value })} maxLength={240} /></label>
            <label>Discount type<select value={couponDraft.discount_type} onChange={(event) => {
              const discount_type = event.target.value;
              if (discount_type === "percentage" || discount_type === "fixed") setCouponDraft({ ...couponDraft, discount_type });
            }}>
              <option value="percentage">Percentage</option>
              <option value="fixed">Fixed amount (paise)</option>
            </select></label>
            <label>{couponDraft.discount_type === "percentage" ? "Discount (%)" : "Discount (paise)"}<input type="number" min="1" max={couponDraft.discount_type === "percentage" ? 100 : undefined} value={couponDraft.discount_value} onChange={(event) => setCouponDraft({ ...couponDraft, discount_value: Number(event.target.value) })} required /></label>
            <label>Maximum discount (paise)<input type="number" min="0" value={couponDraft.max_discount_paise ?? ""} onChange={(event) => setCouponDraft({ ...couponDraft, max_discount_paise: event.target.value ? Number(event.target.value) : null })} /></label>
            <label>Minimum order (paise)<input type="number" min="0" value={couponDraft.minimum_order_paise} onChange={(event) => setCouponDraft({ ...couponDraft, minimum_order_paise: Number(event.target.value) })} required /></label>
            <label>Starts at<input type="datetime-local" value={couponDraft.starts_at ? dateTimeLocalValue(couponDraft.starts_at) : ""} onChange={(event) => setCouponDraft({ ...couponDraft, starts_at: event.target.value || null })} /></label>
            <label>Expires at<input type="datetime-local" value={couponDraft.expires_at ? dateTimeLocalValue(couponDraft.expires_at) : ""} onChange={(event) => setCouponDraft({ ...couponDraft, expires_at: event.target.value || null })} /></label>
            <label>Usage limit<input type="number" min="0" value={couponDraft.usage_limit ?? ""} onChange={(event) => setCouponDraft({ ...couponDraft, usage_limit: event.target.value ? Number(event.target.value) : null })} /></label>
            <label className="portal-checkbox"><input type="checkbox" checked={couponDraft.is_active} onChange={(event) => setCouponDraft({ ...couponDraft, is_active: event.target.checked })} /> Active</label>
            <div className="portal-row-actions">
              <button className="primary-button" disabled={couponChange.isPending}>{couponChange.isPending ? "Saving..." : editingCouponId === null ? "Create coupon" : "Save coupon"}</button>
              {(couponDraft.code || editingCouponId !== null) && <button className="outline-button" type="button" onClick={() => { setCouponDraft(emptyCoupon); setEditingCouponId(null); }}>Clear</button>}
            </div>
          </form>
          {coupons.isPending ? <p role="status">Loading coupons...</p> : (
            <div className="portal-table-wrap"><table className="portal-table">
              <thead><tr><th>Code</th><th>Discount</th><th>Minimum</th><th>Usage</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>{coupons.data?.map((coupon) => (
                <tr key={coupon.id}>
                  <td><strong>{coupon.code}</strong><small>{coupon.description || "No description"}</small></td>
                  <td>{coupon.discount_type === "percentage" ? `${coupon.discount_value}%` : money(coupon.discount_value)}<small>{coupon.max_discount_paise === null ? "No cap" : `Cap ${money(coupon.max_discount_paise)}`}</small></td>
                  <td>{money(coupon.minimum_order_paise)}</td>
                  <td>{coupon.usage_count} / {coupon.usage_limit ?? "∞"}</td>
                  <td><span className="status-pill">{coupon.is_active ? "active" : "inactive"}</span><small>{coupon.expires_at ? `Expires ${new Date(coupon.expires_at).toLocaleDateString()}` : "No expiry"}</small></td>
                  <td><div className="portal-row-actions">
                    <button className="outline-button" onClick={() => editCoupon(coupon)}>Edit</button>
                    <button className="outline-button" disabled={coupon.usage_count > 0 || couponRemove.isPending} title={coupon.usage_count > 0 ? "Coupons with redemption history cannot be deleted" : undefined} onClick={() => {
                      if (window.confirm(`Delete coupon ${coupon.code}?`)) couponRemove.mutate(coupon.id);
                    }}>Delete</button>
                  </div></td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {tab === "reviews" && isAdmin && (
        <section className="portal-section">
          <h2>Customer reviews</h2>
          <p>Only reviews from delivered purchases are eligible. Approve appropriate feedback before it appears publicly.</p>
          {reviews.isPending ? <p role="status">Loading customer reviews...</p> : reviews.isError ? (
            <p className="portal-error" role="alert">Customer reviews could not be loaded.</p>
          ) : reviews.data.length === 0 ? (
            <div className="portal-empty"><h2>No reviews submitted</h2><p>Verified reviews will appear here for moderation.</p></div>
          ) : (
            <div className="portal-table-wrap"><table className="portal-table">
              <thead><tr><th>Product</th><th>Rating</th><th>Verified feedback</th><th>Status</th><th>Submitted</th><th>Moderation</th></tr></thead>
              <tbody>{reviews.data.map((item: ProductReview) => (
                <tr key={item.id}>
                  <td>{item.product_name}</td>
                  <td aria-label={`${item.rating} out of 5 stars`}>{item.rating} / 5</td>
                  <td>{item.body}</td>
                  <td><span className="status-pill">{item.status}</span></td>
                  <td>{new Date(item.created_at).toLocaleDateString()}</td>
                  <td><div className="portal-row-actions">
                    <button
                      className="outline-button"
                      disabled={reviewModeration.isPending || item.status === "approved"}
                      onClick={() => reviewModeration.mutate({ reviewId: item.id, status: "approved" })}
                    >Approve</button>
                    <button
                      className="outline-button"
                      disabled={reviewModeration.isPending || item.status === "rejected"}
                      onClick={() => reviewModeration.mutate({ reviewId: item.id, status: "rejected" })}
                    >Reject</button>
                  </div></td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {tab === "sales" && isAdmin && (
        <section className="portal-section">
          <div className="portal-section-heading">
            <div>
              <h2>Sales report</h2>
              <p>Daily order counts and collected revenue in Indian Standard Time.</p>
            </div>
            <label>Reporting period
              <select value={salesDays} onChange={(event) => setSalesDays(Number(event.target.value))}>
                <option value={30}>Last 30 days</option>
                <option value={90}>Last 90 days</option>
                <option value={365}>Last 365 days</option>
              </select>
            </label>
          </div>
          {salesReport.isPending ? <p role="status">Loading sales report...</p> : (
            <div className="portal-table-wrap"><table className="portal-table">
              <thead><tr><th>Date (IST)</th><th>Total orders</th><th>Paid orders</th><th>Revenue</th></tr></thead>
              <tbody>{salesReport.data?.map((row) => (
                <tr key={row.date}>
                  <td>{row.date}</td>
                  <td>{row.total_orders}</td>
                  <td>{row.paid_orders}</td>
                  <td>{money(row.revenue_paise)}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {tab === "inventory" && (
        <section className="portal-section">
          <h2>Inventory</h2>
          {inventory.isPending ? <p role="status">Loading inventory...</p> : (
            <div className="portal-table-wrap"><table className="portal-table">
              <thead><tr><th>Product</th><th>On hand</th><th>Reserved</th><th>Available</th><th>Adjustment</th></tr></thead>
              <tbody>{inventory.data?.map((item) => (
                <tr key={item.product_id}>
                  <td>{item.product_name}</td><td>{item.on_hand}</td><td>{item.reserved}</td><td>{item.available}</td>
                  <td><form className="assign-form" onSubmit={(event) => {
                    event.preventDefault();
                    const delta = Number(deltas[item.product_id]);
                    if (Number.isInteger(delta) && delta !== 0) stockChange.mutate({ productId: item.product_id, delta });
                  }}>
                    <input aria-label={`Stock adjustment for ${item.product_name}`} type="number" value={deltas[item.product_id] || ""} onChange={(event) => setDeltas({ ...deltas, [item.product_id]: event.target.value })} />
                    <button className="outline-button" disabled={stockChange.isPending}>Adjust</button>
                  </form></td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {tab === "customers" && (
        <section className="portal-section">
          <h2>Customers</h2>
          {customers.isPending ? <p role="status">Loading customers...</p> : (
            <div className="portal-table-wrap"><table className="portal-table">
              <thead><tr><th>Name</th><th>Email</th><th>Phone</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>{customers.data?.map((customer) => (
                <tr key={customer.id}>
                  <td>{customer.full_name}</td><td>{customer.email}</td><td>{customer.phone || "—"}</td>
                  <td><span className="status-pill">{customer.is_active === false ? "inactive" : "active"}</span></td>
                  <td><button className="outline-button" disabled={customerStatusChange.isPending} onClick={() => {
                    if (window.confirm(`${customer.is_active === false ? "Activate" : "Deactivate"} ${customer.full_name}?`)) {
                      customerStatusChange.mutate({ id: customer.id, isActive: customer.is_active === false });
                    }
                  }}>{customer.is_active === false ? "Activate" : "Deactivate"}</button></td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}
      {tab === "team" && isAdmin && (
        <section className="portal-section">
          <h2>Team access</h2>
          <p>Create staff and delivery accounts. Share passwords with team members through a secure channel.</p>
          {(staffChange.isError || staffPhoneChange.isError) && (
            <p className="portal-error" role="alert">Team account changes could not be saved. Check that the phone number is unique and try again.</p>
          )}
          <form className="area-editor product-editor" onSubmit={(event) => {
            event.preventDefault();
            setActionMessage("");
            staffChange.mutate({
              ...staffDraft,
              phone: staffDraft.phone?.trim() || null,
              ...((staffDraft.email ?? "").trim()
                ? { email: staffDraft.email?.trim().toLowerCase() }
                : {}),
            });
          }}>
            <label>Full name<input value={staffDraft.full_name} onChange={(event) => setStaffDraft({ ...staffDraft, full_name: event.target.value })} minLength={2} maxLength={120} required /></label>
            {staffDraft.role !== "delivery" && <label>Email<input type="email" autoComplete="email" value={staffDraft.email ?? ""} onChange={(event) => setStaffDraft({ ...staffDraft, email: event.target.value })} required /></label>}
            <label>Temporary password<input type="password" autoComplete="new-password" value={staffDraft.password} onChange={(event) => setStaffDraft({ ...staffDraft, password: event.target.value })} minLength={12} maxLength={128} required /></label>
            <label>Phone number{staffDraft.role === "delivery" ? "" : " (optional)"}<input type="tel" value={staffDraft.phone ?? ""} onChange={(event) => setStaffDraft({ ...staffDraft, phone: event.target.value || null })} pattern="\+?[0-9]{10,15}" required={staffDraft.role === "delivery"} /></label>
            <label>Role<select value={staffDraft.role} onChange={(event) => {
              const role = event.target.value;
              if (role === "staff" || role === "delivery") setStaffDraft({ ...staffDraft, role });
            }}>
              <option value="delivery">Delivery partner</option>
              <option value="staff">Operations staff</option>
            </select></label>
            <button className="primary-button" disabled={staffChange.isPending}>{staffChange.isPending ? "Creating account..." : "Create team account"}</button>
          </form>
          {staff.isPending ? <p role="status">Loading team...</p> : (
            <div className="portal-table-wrap"><table className="portal-table">
              <thead><tr><th>Name</th><th>Email</th><th>Phone</th><th>Role</th><th>Status / actions</th></tr></thead>
              <tbody>{staff.data?.map((member) => (
                <tr key={member.id}>
                  <td>{member.full_name}</td><td>{member.role === "delivery" ? "Not required" : member.email}</td>
                  <td>
                    <div className="portal-row-actions">
                      <input
                        type="tel"
                        aria-label={`Phone number for ${member.full_name}`}
                        value={staffPhoneDrafts[member.id] ?? member.phone ?? ""}
                        onChange={(event) => setStaffPhoneDrafts({ ...staffPhoneDrafts, [member.id]: event.target.value })}
                        pattern="\+?[0-9]{10,15}"
                      />
                      <button
                        className="outline-button"
                        disabled={staffPhoneChange.isPending || !staffPhoneDrafts[member.id]?.trim() || staffPhoneDrafts[member.id] === member.phone}
                        onClick={() => staffPhoneChange.mutate({ id: member.id, phone: staffPhoneDrafts[member.id].trim() })}
                      >Save phone</button>
                    </div>
                  </td>
                  <td>{member.role === "delivery" ? "Delivery partner" : "Operations staff"}</td>
                  <td>
                    <span className="status-pill">{member.is_active === false ? "inactive" : "active"}</span>
                    <div className="portal-row-actions">
                      <button className="outline-button" disabled={staffStatusChange.isPending} onClick={() => {
                        if (window.confirm(`${member.is_active === false ? "Activate" : "Deactivate"} ${member.full_name}?`)) {
                          staffStatusChange.mutate({ id: member.id, isActive: member.is_active === false });
                        }
                      }}>{member.is_active === false ? "Activate" : "Deactivate"}</button>
                      {member.role === "delivery" && <button className="outline-button" disabled={staffPasswordReset.isPending} onClick={() => {
                        const password = window.prompt("Enter a secure temporary password (12+ characters)");
                        if (password) staffPasswordReset.mutate({ id: member.id, password });
                      }}>Reset password</button>}
                    </div>
                  </td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}
      <a className="portal-return" href="/">Return to shop</a>
    </main>
  );
}
