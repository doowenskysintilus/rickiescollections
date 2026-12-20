"use server";

import { redirect } from "next/navigation";

import { api } from "@/services/api";
import { GUIDE_COLUMNS, GUIDE_ROWS } from "@/types/fashion";

// Authorization is enforced by the API on every call; these actions only forward the form.
const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const PAGE = "/admin/guides-tailles";

export async function saveSizeGuide(form: FormData) {
  const rows = [];
  for (let i = 0; i < GUIDE_ROWS; i++) {
    const values = Object.fromEntries(
      GUIDE_COLUMNS.flatMap(([key]) => {
        const value = text(form, `${key}_${i}`).replace(",", ".");
        return value ? [[key, value]] : [];
      }),
    );
    const size = text(form, `size_${i}`);
    if (!size && Object.keys(values).length > 0) redirect(`${PAGE}?m=size_without_name`);
    if (size) rows.push({ size, ...values });
  }
  const result = await api(`/admin/size-guides`, {
    method: "PUT",
    body: {
      brand_id: Number(form.get("brand_id")) || null,
      category_id: Number(form.get("category_id")) || null,
      size_system: text(form, "size_system"),
      source: text(form, "source"),
      notes: text(form, "notes"),
      notes_en: text(form, "notes_en"),
      rows,
    },
  });
  if (result.code === "validation_error") redirect(`${PAGE}?m=invalid_size_guide`);
  redirect(`${PAGE}?m=${result.ok ? "ok" : result.code}`);
}

export async function deleteSizeGuide(form: FormData) {
  const result = await api(`/admin/size-guides/${Number(form.get("guide_id"))}`, {
    method: "DELETE",
  });
  redirect(`${PAGE}?m=${result.ok ? "ok" : result.code}`);
}
