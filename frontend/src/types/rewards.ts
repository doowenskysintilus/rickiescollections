/** One quarter's gift, as its seller sees it. */
export interface Reward {
  id: number;
  start: string;
  class_name: string;
  cash: string;
  /** What the same gift is worth in articles of the shop. */
  articles: string;
  article_share: string;
  currency: string;
  choose_by: string;
  chosen: boolean;
  cash_due: string | null;
  picks: { title: string; name: string; price: string; sku?: string }[];
  delivered: boolean;
}

/** What a seller earned, received and is still owed, in one currency. */
export interface Earnings {
  currency: string;
  orders: number;
  commission: string;
  gifts: string;
  paid: string;
  left: string;
}

export interface Payout {
  id: number;
  amount: string;
  currency: string;
  paid_on: string;
  reference: string;
}

export interface SellerRules {
  classes: {
    class_name: string;
    orders: number;
    revenue: string;
    commission: string;
    gift_min: string;
    gift_max: string;
    gradual: boolean;
  }[];
  max_refunded: string;
  revenue_bonus: string;
  item_bonus: string;
  item_price: string;
  highest: string;
  currency: string;
}

export type CurrentRules = SellerRules & { upcoming: SellerRules | null; upcoming_on: string };

interface Missing {
  orders_left: number;
  revenue_left: string;
}

/** Where a seller stands in the current quarter. */
export interface Standing {
  class_name: string;
  commission: string;
  currency: string;
  start: string;
  end: string;
  checked_on: string;
  orders: number;
  revenue: string;
  refund_blocked: boolean;
  keep: Missing | null;
  next: (Missing & { class_name: string; commission: string; must_wait: boolean }) | null;
  gift: {
    class_name: string;
    base: string;
    revenue_bonus: string;
    item_bonus: string;
    largest: string;
    cash: string;
    articles: string;
  } | null;
}

/** "2026-07-01" -> [3, 2026]. */
export function quarterOf(start: string): [number, number] {
  return [Math.ceil(Number(start.slice(5, 7)) / 3), Number(start.slice(0, 4))];
}
