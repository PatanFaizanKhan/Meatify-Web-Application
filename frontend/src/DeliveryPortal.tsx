import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { fetchDeliveryAssignments, updateDeliveryStatus } from "./api";
import PortalLogin from "./PortalLogin";
import { clearSession, readStoredUser } from "./session";
import type { User } from "./types";

const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(paise / 100);

export default function DeliveryPortal() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [user, setUser] = useState<User | null>(readStoredUser);
  const [view, setView] = useState<"active" | "history">("active");
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [failureReasons, setFailureReasons] = useState<Record<number, string>>({});
  const [codConfirmed, setCodConfirmed] = useState<Record<number, boolean>>({});
  const queryClient = useQueryClient();
  const isDelivery = user?.role === "delivery";
  useEffect(() => {
    if (isDelivery && pathname === "/delivery/login") {
      navigate("/delivery", { replace: true });
    }
  }, [isDelivery, navigate, pathname]);
  const assignments = useQuery({
    queryKey: ["delivery-assignments", user?.id],
    queryFn: fetchDeliveryAssignments,
    enabled: isDelivery,
    refetchInterval: isDelivery ? 15_000 : false,
  });
  const updateStatus = useMutation({
    mutationFn: ({ id, status, note, codCollected, failureReason }: { id: number; status: "accepted" | "picked_up" | "out_for_delivery" | "delivered" | "failed"; note: string; codCollected?: boolean; failureReason?: string }) =>
      codCollected !== undefined || failureReason !== undefined
        ? updateDeliveryStatus(id, status, note, { cod_collected: codCollected, failure_reason: failureReason })
        : updateDeliveryStatus(id, status, note),
    onSuccess: (_, variables) => {
      setNotes((current) => ({ ...current, [variables.id]: "" }));
      return queryClient.invalidateQueries({ queryKey: ["delivery-assignments", user?.id] });
    },
  });

  if (!isDelivery) {
    return (
      <main className="portal-page">
        <PortalLogin
          title="Delivery partner portal"
          expectedRole="delivery"
          allowEmailPasswordReset={false}
          onAuthenticated={setUser}
        />
      </main>
    );
  }

  const visibleAssignments = assignments.data?.filter((assignment) =>
    view === "active"
      ? assignment.status !== "delivered" && assignment.status !== "cancelled"
      : assignment.status === "delivered" || assignment.status === "cancelled",
  ) ?? [];

  return (
    <main className="portal-page">
      <header className="portal-heading">
        <div><span className="eyebrow">MEATIFY DELIVERY</span><h1>My delivery jobs</h1><p>{user.full_name}</p></div>
        <button className="outline-button" onClick={() => { clearSession(); setUser(null); navigate("/delivery/login", { replace: true }); }}>Sign out</button>
      </header>
      {updateStatus.isError && <p className="portal-error" role="alert">Status update failed. Refresh your assignments and try again.</p>}
      <nav className="portal-tabs" aria-label="Delivery job views">
        <button className={view === "active" ? "active" : ""} onClick={() => setView("active")}>Active jobs</button>
        <button className={view === "history" ? "active" : ""} onClick={() => setView("history")}>History</button>
        <button className="outline-button" onClick={() => void assignments.refetch()} disabled={assignments.isFetching}>Refresh</button>
      </nav>
      {assignments.isPending ? (
        <p role="status">Loading assigned deliveries...</p>
      ) : assignments.isError ? (
        <p className="portal-error" role="alert">We couldn't load your assignments.</p>
      ) : visibleAssignments.length === 0 ? (
        <section className="portal-empty"><h2>No assigned deliveries</h2><p>New jobs will appear here when operations assigns them to you.</p></section>
      ) : (
        <div className="delivery-job-list">
          {visibleAssignments.map((assignment) => (
            <article className="delivery-job" key={assignment.id}>
              <header><div><span className="eyebrow">{assignment.order.order_number}</span><h2>{assignment.status.replace(/_/g, " ")}</h2></div><strong>{money(assignment.order.total_paise)}</strong></header>
              <p><strong>{assignment.order.delivery_recipient_name}</strong> · <a href={`tel:${assignment.order.delivery_phone}`}>{assignment.order.delivery_phone}</a></p>
              <p>Payment: {assignment.order.payment_method} · {assignment.order.payment_status}</p>
              <p>{assignment.order.delivery_line1}{assignment.order.delivery_line2 ? `, ${assignment.order.delivery_line2}` : ""}{assignment.order.delivery_landmark ? `, ${assignment.order.delivery_landmark}` : ""}, {assignment.order.pincode}</p>
              <a
                className="delivery-map-link"
                href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent([
                  assignment.order.delivery_line1,
                  assignment.order.delivery_line2,
                  assignment.order.delivery_landmark,
                  assignment.order.pincode,
                ].filter(Boolean).join(", "))}`}
                target="_blank"
                rel="noreferrer"
              >Open delivery address in Maps</a>
              <ul>{assignment.order.items.map((item) => (
                <li key={`${assignment.id}-${item.product_id}`}>{item.quantity} × {item.product_name}</li>
              ))}</ul>
              {assignment.status !== "delivered" && assignment.status !== "cancelled" && (
                <label className="delivery-note">Delivery note (optional)
                  <textarea
                    rows={2}
                    maxLength={300}
                    value={notes[assignment.id] || ""}
                    onChange={(event) => setNotes({ ...notes, [assignment.id]: event.target.value })}
                  />
                </label>
              )}
              <div className="portal-row-actions">
                {assignment.status === "assigned" && (
                  <button
                    className="primary-button"
                    disabled={updateStatus.isPending}
                    onClick={() => updateStatus.mutate({ id: assignment.id, status: "accepted", note: notes[assignment.id] || "" })}
                  >Accept delivery</button>
                )}
                {assignment.status === "accepted" && (
                  <button
                    className="primary-button"
                    disabled={updateStatus.isPending || assignment.order.status !== "ready_for_pickup"}
                    onClick={() => updateStatus.mutate({ id: assignment.id, status: "picked_up", note: notes[assignment.id] || "" })}
                  >Mark picked up</button>
                )}
                {assignment.status === "picked_up" && (
                  <button
                    className="primary-button"
                    disabled={updateStatus.isPending}
                    onClick={() => updateStatus.mutate({ id: assignment.id, status: "out_for_delivery", note: notes[assignment.id] || "" })}
                  >Mark out for delivery</button>
                )}
                {assignment.status === "accepted" && assignment.order.status === "out_for_delivery" && (
                  <span className="portal-status-note">Order is already out for delivery</span>
                )}
                {assignment.status === "accepted" && assignment.order.status !== "ready_for_pickup" && (
                  <span className="portal-status-note">
                    {assignment.order.status === "preparing"
                      ? "Accepted — order preparation is in progress."
                      : "Accepted — waiting for order pickup readiness."}
                  </span>
                )}
                {assignment.status === "out_for_delivery" && (
                  <>
                    {assignment.order.payment_method === "cod" && (
                      <label className="portal-checkbox">
                        <input
                          type="checkbox"
                          checked={codConfirmed[assignment.id] || false}
                          onChange={(event) => setCodConfirmed({ ...codConfirmed, [assignment.id]: event.target.checked })}
                        /> COD payment collected
                      </label>
                    )}
                    <button
                      className="primary-button"
                      disabled={updateStatus.isPending || (
                        (assignment.order.payment_method === "razorpay" && assignment.order.payment_status !== "paid") ||
                        (assignment.order.payment_method === "cod" && !codConfirmed[assignment.id])
                      )}
                      onClick={() => updateStatus.mutate({
                        id: assignment.id,
                        status: "delivered",
                        note: notes[assignment.id] || "",
                        codCollected: assignment.order.payment_method === "cod",
                      })}
                    >Mark delivered</button>
                    <label className="delivery-note">Failed delivery reason
                      <input
                        value={failureReasons[assignment.id] || ""}
                        maxLength={300}
                        onChange={(event) => setFailureReasons({ ...failureReasons, [assignment.id]: event.target.value })}
                        placeholder="Required if delivery fails"
                      />
                    </label>
                    <button
                      className="outline-button"
                      disabled={updateStatus.isPending || !(failureReasons[assignment.id] || "").trim()}
                      onClick={() => updateStatus.mutate({
                        id: assignment.id,
                        status: "failed",
                        note: notes[assignment.id] || "",
                        failureReason: failureReasons[assignment.id] || "",
                      })}
                    >Mark failed</button>
                  </>
                )}
                {assignment.status === "delivered" && <span className="portal-success">Delivered</span>}
              </div>
              {assignment.delivered_at && <small>Delivered {new Date(assignment.delivered_at).toLocaleString()}</small>}
            </article>
          ))}
        </div>
      )}
      <a className="portal-return" href="/">Return to shop</a>
    </main>
  );
}
