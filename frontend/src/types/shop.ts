export interface Me {
  id: number;
  email: string;
  roles: string[];
  permissions: string[];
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

export interface Cart {
  token: string | null;
  currency: string;
  items: CartLine[];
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
  sale_starts_at: string | null;
  sale_ends_at: string | null;
  on_sale: boolean;
}
