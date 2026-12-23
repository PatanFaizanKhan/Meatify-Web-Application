import { useQuery } from "@tanstack/react-query";
import { checkServiceability } from "./api";

export function useDeliveryQuote(pincode: string, subtotalPaise: number) {
  return useQuery({
    queryKey: ["delivery-quote", pincode, subtotalPaise],
    queryFn: () => checkServiceability(pincode, subtotalPaise),
    enabled: /^[0-9]{6}$/.test(pincode),
    retry: false,
  });
}
