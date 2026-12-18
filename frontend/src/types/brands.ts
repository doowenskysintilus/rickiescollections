export interface BrandAuthorization {
  id: number;
  supplier: string;
  country: "CA" | "US";
  status: "PENDING_VERIFICATION" | "VERIFIED" | "REJECTED" | "SUSPENDED";
  evidence_reference: string | null;
  expires_on: string | null;
  expired: boolean;
}

export interface AdminBrand {
  id: number;
  name: string;
  brand_type: "OWN_BRAND" | "THIRD_PARTY_BRAND";
  authorizations: BrandAuthorization[];
}
