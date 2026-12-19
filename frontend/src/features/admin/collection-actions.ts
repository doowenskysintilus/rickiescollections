"use server";

import { redirect } from "next/navigation";

import { api } from "@/services/api";

// Authorization and validation are enforced by the API on every call.
const PAGE = "/admin/collections";

/** Returns an error code so that the form keeps what was typed. */
export async function saveCollection(_previous: string, form: FormData): Promise<string> {
  const id = Number(form.get("id")) || null;
  const result = await api<{ id?: number }>(id ? `${PAGE}/${id}` : PAGE, {
    method: id ? "PUT" : "POST",
    body: JSON.parse(String(form.get("payload"))),
  });
  if (!result.ok) return result.code || "unknown";
  redirect(`${PAGE}/${id ?? result.data.id}?m=ok`);
}

export async function setCollectionPublished(form: FormData) {
  const id = Number(form.get("id"));
  const result = await api(`${PAGE}/${id}/status`, {
    method: "PUT",
    body: { active: form.get("active") === "true" },
  });
  redirect(`${PAGE}/${id}?m=${result.ok ? "ok" : result.code}`);
}

export async function deleteCollection(form: FormData) {
  const result = await api(`${PAGE}/${Number(form.get("id"))}`, { method: "DELETE" });
  redirect(`${PAGE}?m=${result.ok ? "ok" : result.code}`);
}
