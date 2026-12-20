export type RewardBasis = "SALES" | "REVENUE";

/** What the winner sees too. */
export interface Reward {
  id: number;
  start: string;
  basis: RewardBasis;
  place: number;
  gift: string;
  delivered: boolean;
}

/** "2026-07-01" -> [3, 2026]. */
export function quarterOf(start: string): [number, number] {
  return [Math.ceil(Number(start.slice(5, 7)) / 3), Number(start.slice(0, 4))];
}
