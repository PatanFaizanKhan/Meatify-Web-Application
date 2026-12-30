import { ArrowRight } from "lucide-react";
import { useDeliveryQuote } from "./useDeliveryQuote";

const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(paise / 100);

interface Props {
  pincode: string;
  subtotalPaise: number;
  discountPaise?: number;
  onChoosePincode?: () => void;
}

export default function DeliveryQuote({
  pincode,
  subtotalPaise,
  discountPaise = 0,
  onChoosePincode,
}: Props) {
  const quote = useDeliveryQuote(pincode, subtotalPaise);

  if (!/^[0-9]{6}$/.test(pincode)) {
    return (
      <section className="delivery-quote" aria-live="polite">
        <p>Enter a delivery PIN code to calculate availability and charges.</p>
        {onChoosePincode && (
          <button className="quote-action" onClick={onChoosePincode}>
            Choose PIN code <ArrowRight size={13} />
          </button>
        )}
      </section>
    );
  }

  if (quote.isPending) {
    return <p className="delivery-quote" role="status">Calculating delivery quote...</p>;
  }

  if (quote.isError) {
    return (
      <section className="delivery-quote" role="alert">
        <p>Delivery charges could not be calculated.</p>
        <button className="quote-action" onClick={() => void quote.refetch()}>Try again</button>
      </section>
    );
  }

  if (!quote.data.serviceable) {
    return (
      <section className="delivery-quote" role="status">
        <p>Delivery is not available to PIN code {pincode}.</p>
        {onChoosePincode && (
          <button className="quote-action" onClick={onChoosePincode}>
            Change PIN code <ArrowRight size={13} />
          </button>
        )}
      </section>
    );
  }

  const deliveryFee = quote.data.delivery_fee_paise ?? 0;
  const threshold = quote.data.free_delivery_threshold_paise;

  return (
    <section className="delivery-quote" aria-live="polite">
      <div className="delivery-quote-row">
        <span>Delivery to {quote.data.area || pincode}</span>
        <strong>{deliveryFee === 0 ? "Free" : money(deliveryFee)}</strong>
      </div>
      {threshold !== null && threshold !== undefined && subtotalPaise < threshold && (
        <p>Add {money(threshold - subtotalPaise)} more for free delivery.</p>
      )}
      {threshold !== null && threshold !== undefined && subtotalPaise >= threshold && (
        <p>Free delivery applied.</p>
      )}
      {quote.data.estimated_delivery_minutes && (
        <p>Estimated delivery: about {quote.data.estimated_delivery_minutes} minutes.</p>
      )}
      {discountPaise > 0 && (
        <div className="delivery-quote-row">
          <span>Coupon discount</span>
          <strong>−{money(discountPaise)}</strong>
        </div>
      )}
      <div className="delivery-quote-row delivery-quote-total">
        <span>Estimated total</span>
        <strong>{money(Math.max(0, subtotalPaise + deliveryFee - discountPaise))}</strong>
      </div>
    </section>
  );
}
