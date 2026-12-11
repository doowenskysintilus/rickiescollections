import { API_URL } from "@/lib/cookies";

/** Passes Stripe's notification to the API untouched: the signature covers the exact bytes. */
export async function POST(request: Request) {
  const body = await request.arrayBuffer();
  if (body.byteLength > 256 * 1024) return new Response(null, { status: 413 });
  const upstream = await fetch(`${API_URL}/webhooks/stripe`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Stripe-Signature": request.headers.get("stripe-signature") ?? "",
    },
    body,
    cache: "no-store",
  });
  return new Response(null, { status: upstream.status });
}
