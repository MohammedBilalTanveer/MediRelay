const REASON_TEXT: Record<string, string> = {
  NO_RECIPIENT_GAP: 'The recipient has no projected shortage in this horizon.',
  DATA_INSUFFICIENT: 'There is not enough consumption data to assess this reliably.',
  NO_TRANSPORT_ROUTE: 'No transport route exists between these facilities.',
  TRANSPORT_ROUTE_UNAVAILABLE: 'The transport route is currently unavailable.',
  TRANSPORT_EXCEEDS_SHORTAGE_WINDOW: 'Transport would take longer than the shortage window.',
  DONOR_CLOSED_OR_INACTIVE: 'The donor facility is closed or inactive.',
  DONOR_PROTECTED_STOCK_BREACH: "The transfer would breach the donor's protected stock.",
  INSUFFICIENT_TRANSFERABLE_QUANTITY: 'Not enough transferable stock after protected stock.',
  STOCK_ALREADY_RESERVED: 'The stock is already reserved for other transfers.',
  NO_ELIGIBLE_BATCH: 'No eligible batch is available to transfer.',
  BATCH_EXPIRES_BEFORE_ARRIVAL: 'The batch would expire before it can be used on arrival.',
  RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY: 'The recipient cannot consume the batch before expiry.',
  COLD_CHAIN: 'The route or facility does not support cold-chain storage.',
  STORAGE_REQUIREMENT_UNSUPPORTED: 'The recipient cannot meet the storage requirement.',
  PARTIAL_COVERAGE: 'Only part of the recipient gap can be covered.',
  INBOUND_OVERDUE: 'Some inbound supply is overdue and is not counted.',
  LEAD_TIME_UNKNOWN: 'Supplier lead time is unknown.',
  SUPPLIER_PACK_DATA_UNAVAILABLE: 'Supplier pack size or minimum order data is unavailable.',
  PACK_ROUNDING_APPLIED: 'The quantity was rounded up to a whole supplier pack.',
  MOQ_APPLIED: 'The quantity was raised to the supplier minimum order.',
  PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT:
    'A new order cannot arrive before the projected stockout.',
  ORDER_RECOMMENDED: 'An order is recommended.',
  NO_ORDER_NEEDED: 'No order is needed.',
  NOT_COMPUTABLE: 'A recommendation cannot be computed from the available data.',
  STOCKOUT_WITHIN_CRITICAL_WINDOW: 'Stockout expected within the critical window.',
  STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE: 'Stockout before a new order could arrive.',
  STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER: 'Stockout within supplier lead time plus buffer.',
  STOCKOUT_WITHIN_HORIZON: 'Stockout expected within the forecast horizon.',
  NO_STOCKOUT_WITHIN_HORIZON: 'No stockout expected within the horizon.',
  BELOW_REORDER_POINT: 'Usable stock is below the reorder point.',
  CONFIRMED_INBOUND_APPLIED: 'Confirmed inbound supply is counted.',
  ZERO_USABLE_STOCK: 'No usable stock on hand.',
  INSUFFICIENT_DEMAND_HISTORY: 'Not enough consumption history.',
  NO_VALID_POSITIVE_DEMAND_BASELINE: 'No valid demand baseline could be formed.',
  ZERO_OBSERVED_DEMAND: 'No consumption observed in the window.',
  IMPUTED_DAYS_EXCLUDED: 'Imputed days were excluded from the average.',
  DUPLICATE_OBSERVATIONS_EXCLUDED: 'Duplicate observations were excluded.',
  SHORT_WINDOW_INSUFFICIENT: 'Too few observed days in the 7-day window.',
  MEDIUM_WINDOW_INSUFFICIENT: 'Too few observed days in the 30-day window.',
  UNDERSERVED_FACILITY:
    'Has critical items but received no transfers while a facility with fewer critical items did.',
};

/** Plain-language text for a reason or warning code; unknown codes fall back to the raw code. */
export function reasonText(code: string): string {
  return REASON_TEXT[code] ?? code;
}
