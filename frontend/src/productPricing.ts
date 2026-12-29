export function productDiscountPercent(
  pricePaise: number,
  compareAtPricePaise?: number | null,
): number | null {
  if (
    compareAtPricePaise === null
    || compareAtPricePaise === undefined
    || pricePaise <= 0
    || compareAtPricePaise <= pricePaise
  ) return null;

  return Math.round((compareAtPricePaise - pricePaise) * 100 / compareAtPricePaise);
}
