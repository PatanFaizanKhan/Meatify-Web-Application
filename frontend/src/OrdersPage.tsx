import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { cancelOrder, fetchOrderTimeline, fetchOrders } from "./api";
import CustomerSignIn from "./CustomerSignIn";
import { clearSession, readStoredUser, saveSession } from "./session";
import type { User } from "./types";

const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(paise / 100);

function OrderTimeline({ orderId }: { orderId: number }) {
  const timeline = useQuery({
    queryKey: ["order-timeline", orderId],
    queryFn: () => fetchOrderTimeline(orderId),
    refetchInterval: 30_000,
  });
  if (timeline.isPending) return <p role="status">Loading order timeline...</p>;
  if (timeline.isError) return <p className="portal-error" role="alert">Order timeline could not be loaded.</p>;
  return (
    <ol className="order-timeline" aria-label="Order status timeline">
      {timeline.data.map((entry, index) => (
        <li key={`${entry.status}-${entry.created_at}-${index}`}>
          <strong>{entry.status.replace(/_/g, " ")}</strong>
          <time>{new Date(entry.created_at).toLocaleString()}</time>
          {entry.note && <p>{entry.note}</p>}
        </li>
      ))}
    </ol>
  );
}

export default function OrdersPage() {
  const [user, setUser] = useState<User | null>(readStoredUser);
  const [expandedOrderId, setExpandedOrderId] = useState<number | null>(null);
  const queryClient = useQueryClient();
  const signedInCustomer = user?.role === "customer";
  const orders = useQuery({
    queryKey: ["customer-orders", user?.id],
    queryFn: fetchOrders,
    enabled: signedInCustomer,
    refetchInterval: signedInCustomer ? 30_000 : false,
  });
  const cancel = useMutation({
    mutationFn: cancelOrder,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["customer-orders", user?.id] }),
  });

  if (!signedInCustomer) {
    return (
      <main className="portal-page">
        <CustomerSignIn onAuthenticated={(session) => {
          saveSession(session);
          setUser(session.user);
        }} />
      </main>
    );
  }

  return (
    <main className="portal-page">
      <header className="portal-heading">
        <div><span className="eyebrow">YOUR MEATIFY ACCOUNT</span><h1>Order history</h1><p>Signed in as {user.email}</p></div>
        <button className="outline-button" onClick={() => { clearSession(); setUser(null); }}>Sign out</button>
      </header>
      {orders.isPending ? (
        <p role="status">Loading your orders...</p>
      ) : orders.isError ? (
        <p className="portal-error" role="alert">We couldn't load your orders. Please try again.</p>
      ) : orders.data.length === 0 ? (
        <section className="portal-empty"><h2>No orders yet</h2><p>Your next fresh meal is a few clicks away.</p><a className="primary-button" href="/">Browse the shop</a></section>
      ) : (
        <div className="order-list">
          {orders.data.map((order) => (
            <article className="order-card" key={order.id}>
              <header>
                <div><span className="eyebrow">{order.order_number}</span><h2>{order.status.replace(/_/g, " ")}</h2></div>
                <strong>{money(order.total_paise)}</strong>
              </header>
              <p>{new Date(order.created_at).toLocaleString()} · {order.payment_method.toUpperCase()} · payment {order.payment_status}</p>
              <p>{order.delivery_recipient_name} · {order.delivery_line1}, {order.pincode}</p>
              {order.estimated_delivery_minutes && (
                <p>Estimated delivery: about {order.estimated_delivery_minutes} minutes after dispatch.</p>
              )}
              <ul>
                {order.items.map((item) => (
                  <li key={`${order.id}-${item.product_id}`}>
                    {item.quantity} × {item.product_name} — {money(item.line_total_paise)}
                  </li>
                ))}
              </ul>
              {order.status === "confirmed" &&
                order.payment_status === "pending" &&
                order.payment_method === "cod" && (
                  <button
                    className="outline-button"
                    disabled={cancel.isPending}
                    onClick={() => cancel.mutate(order.id)}
                  >
                    {cancel.isPending ? "Cancelling..." : "Cancel order"}
                  </button>
                )}
              <button
                className="checkout-text-button"
                onClick={() => setExpandedOrderId(expandedOrderId === order.id ? null : order.id)}
                aria-expanded={expandedOrderId === order.id}
              >
                {expandedOrderId === order.id ? "Hide" : "View"} order timeline
              </button>
              {expandedOrderId === order.id && <OrderTimeline orderId={order.id} />}
              {cancel.isError && <p className="portal-error" role="alert">Order cancellation failed. Refresh and try again.</p>}
            </article>
          ))}
        </div>
      )}
      <a className="portal-return" href="/">Return to shop</a>
    </main>
  );
}
