"use client";

const LIMIT = 52 * 1024 * 1024;
const PHOTO_LIMIT = 8 * 1024 * 1024;
const LONG_SIDE = 2000;

/**
 * Re-encodes a photo at web size before it is sent; this also drops its metadata (GPS position).
 * Keeps the original when the browser cannot read it or the result is not smaller.
 */
async function shrink(file: File): Promise<File> {
  if (!file.type.startsWith("image/")) return file;
  const bitmap = await createImageBitmap(file).catch(() => null);
  if (!bitmap) return file;
  const scale = Math.min(1, LONG_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/webp", 0.85));
  // Browsers without WebP encoding answer with a PNG: then the original is the better file.
  if (blob?.type !== "image/webp" || blob.size >= file.size) return file;
  return new File([blob], file.name.replace(/\.\w+$/, ".webp"), { type: blob.type });
}

async function prepare(input: HTMLInputElement) {
  input.setCustomValidity("Préparation des photos en cours, patientez un instant.");
  const files = await Promise.all([...(input.files ?? [])].map(shrink));
  const transfer = new DataTransfer();
  files.forEach((file) => transfer.items.add(file));
  input.files = transfer.files;
  const total = files.reduce((sum, file) => sum + file.size, 0);
  const heavy = files.some((f) => f.type.startsWith("image/") && f.size > PHOTO_LIMIT);
  input.setCustomValidity(
    total > LIMIT
      ? "Envoyez 50 Mo au maximum à la fois."
      : heavy
        ? "Chaque photo doit peser 8 Mo au maximum."
        : "",
  );
  input.reportValidity();
}

export function MediaInput() {
  return (
    <input
      id="champ-files"
      name="files"
      type="file"
      multiple
      required
      accept="image/jpeg,image/png,image/webp,video/mp4,video/webm"
      aria-describedby="champ-files-aide"
      className="input py-2.5"
      onChange={(event) => void prepare(event.target)}
    />
  );
}
