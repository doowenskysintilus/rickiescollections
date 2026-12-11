import type { Category } from "@/types/catalog";

/** "Bijoux › Argent sterling 925 › Colliers": names alone repeat from one parent to another. */
export function categoryPath(category: Category, all: Category[]): string {
  const parent = all.find((c) => c.id === category.parent_id);
  return parent ? `${categoryPath(parent, all)} › ${category.name}` : category.name;
}
