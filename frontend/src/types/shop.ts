export interface Me {
  id: number;
  email: string;
  roles: string[];
  permissions: string[];
  email_verified: boolean;
  mfa_enabled: boolean;
  /** Bought without an account: no password yet. */
  guest: boolean;
  /** Staff account that must turn on two-step sign-in before using the back office. */
  mfa_missing: boolean;
}

export interface CartLine {
  variant_id: number;
  title: string;
  slug: string;
  name: string;
  image_url: string | null;
  quantity: number;
  unit_price: string;
  compare_at_price: string | null;
  line_total: string;
  available: boolean;
}

export interface CartBundle {
  id: number;
  title: string;
  slug: string;
  image_url: string | null;
  physical: boolean;
  quantity: number;
  contents: string[];
  packaging: string[];
  gift_message: string;
  unit_price: string;
  packaging_price: string;
  line_total: string;
  available: boolean;
}

export interface Cart {
  token: string | null;
  currency: string;
  items: CartLine[];
  bundles: CartBundle[];
  subtotal: string;
  count: number;
}

export interface Profile {
  email: string;
  first_name: string;
  last_name: string;
  phone: string | null;
  preferred_currency: string;
}

export interface SavedAddress {
  id: number;
  name: string;
  line1: string;
  line2: string;
  city: string;
  region: string;
  postal_code: string;
  country: string;
  phone: string;
}

export interface AdminUser {
  id: number;
  email: string;
  name: string;
  is_active: boolean;
  roles: string[];
  last_login_at: string | null;
}

export interface Article {
  variant_id: number;
  product_title: string;
  status: string;
  name: string;
  sku: string;
  price: string;
  currency: string;
  sale_price: string | null;
  percent: string | null;
  sale_starts_at: string | null;
  sale_ends_at: string | null;
  on_sale: boolean;
  /** Dearest supplier cost with shipping, in the article's currency; null when unknown. */
  cost: string | null;
  /** Largest discount that leaves the shop its minimum margin; null when unknown. */
  max_percent: string | null;
  category_ids: number[];
  brand_id: number;
  product_type: string;
}

export interface ArticleList {
  items: Article[];
  fee_rate: string;
  fee_fixed: string;
  commission_percent: string;
  min_margin_percent: string;
}
