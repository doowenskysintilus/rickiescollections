import { API_URL } from "@/lib/cookies";

const NAME = /^[0-9a-f]{32}\.(jpg|png|webp|mp4|webm)$/;
const FORWARDED = [
  "content-type",
  "content-length",
  "content-range",
  "accept-ranges",
  "cache-control",
  "x-content-type-options",
];

/** Serves uploaded photos and videos; Range requests let videos seek (required by Safari). */
export async function GET(request: Request, { params }: { params: Promise<{ name: string }> }) {
  const { name } = await params;
  if (!NAME.test(name)) return new Response(null, { status: 404 });

  const range = request.headers.get("range");
  const upstream = await fetch(`${API_URL}/media/${name}`, {
    headers: range ? { Range: range } : {},
    cache: "no-store",
  });
  const headers = new Headers();
  for (const key of FORWARDED) {
    const value = upstream.headers.get(key);
    if (value) headers.set(key, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers });
}
