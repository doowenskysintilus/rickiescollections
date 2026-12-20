import { useT } from "#i18n";
import { Field } from "@/components/ui/form";
import type { SavedAddress } from "@/types/shop";

/** The fields of a shipping address, at checkout and in the account. */
export function AddressFields({ address }: { address?: Partial<SavedAddress> }) {
  const t = useT();
  return (
    <div className="mt-5 grid gap-4 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <Field
          label={t("Nom complet")}
          name="name"
          autoComplete="name"
          defaultValue={address?.name}
          required
          minLength={2}
        />
      </div>
      <div className="sm:col-span-2">
        <Field
          label={t("Adresse")}
          name="line1"
          autoComplete="address-line1"
          defaultValue={address?.line1}
          required
          minLength={3}
        />
      </div>
      <div className="sm:col-span-2">
        <Field
          label={t("Appartement, bureau (facultatif)")}
          name="line2"
          autoComplete="address-line2"
          defaultValue={address?.line2}
        />
      </div>
      <Field
        label={t("Ville")}
        name="city"
        autoComplete="address-level2"
        defaultValue={address?.city}
        required
      />
      <Field
        label={t("Province ou État")}
        name="region"
        autoComplete="address-level1"
        defaultValue={address?.region}
        required
        minLength={2}
      />
      <Field
        label={t("Code postal")}
        name="postal_code"
        autoComplete="postal-code"
        defaultValue={address?.postal_code}
        required
      />
      <div>
        <label htmlFor="champ-pays" className="label">
          {t("Pays")}
        </label>
        <select
          id="champ-pays"
          name="country"
          className="input"
          autoComplete="country"
          defaultValue={address?.country}
        >
          <option value="CA">{t("Canada")}</option>
          <option value="US">{t("États-Unis")}</option>
        </select>
      </div>
      <Field
        label={t("Téléphone (facultatif)")}
        name="phone"
        type="tel"
        autoComplete="tel"
        defaultValue={address?.phone}
      />
    </div>
  );
}
