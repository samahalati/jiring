/** Client-side *preview* of how an expense will be split (the server is the source of truth and
 * recomputes with the same largest-remainder rule, so previews match what gets saved). */
export type SplitMode = "equal" | "shares" | "percent" | "exact";

export function allocate(total: number, weights: number[]): number[] {
  const sum = weights.reduce((a, b) => a + b, 0);
  if (!weights.length || sum <= 0) return weights.map(() => 0);
  const shares = weights.map((w) => Math.floor((total * w) / sum));
  const order = weights
    .map((w, i) => ({ i, r: (total * w) % sum }))
    .sort((a, b) => b.r - a.r || a.i - b.i);
  let left = total - shares.reduce((a, b) => a + b, 0);
  for (const { i } of order) if (left-- > 0) shares[i] = (shares[i] ?? 0) + 1;
  return shares;
}

export interface SplitDraft {
  mode: SplitMode;
  included: Record<string, boolean>;
  values: Record<string, number>; // shares weight | percent (0-100) | exact rials
}

export function previewSplit(totalRial: number, memberIds: string[], d: SplitDraft): Record<string, number> {
  const ids = memberIds.filter((id) => d.included[id]);
  if (d.mode === "exact") return Object.fromEntries(ids.map((id) => [id, d.values[id] ?? 0]));
  const weights = ids.map((id) =>
    d.mode === "equal" ? 1 : d.mode === "percent" ? Math.round((d.values[id] ?? 0) * 100) : (d.values[id] ?? 1),
  );
  return Object.fromEntries(allocate(totalRial, weights).map((v, i) => [ids[i] as string, v]));
}

/** Build the API payload for `split_kind` / `split`. */
export function toPayload(_totalRial: number, memberIds: string[], d: SplitDraft): { split_kind: SplitMode; split: Record<string, unknown> } {
  const ids = memberIds.filter((id) => d.included[id]);
  switch (d.mode) {
    case "equal":
      return { split_kind: "equal", split: { members: ids } };
    case "shares":
      return { split_kind: "shares", split: { shares: Object.fromEntries(ids.map((i) => [i, d.values[i] ?? 1])) } };
    case "percent":
      return {
        split_kind: "percent",
        split: { bps: Object.fromEntries(ids.map((i) => [i, Math.round((d.values[i] ?? 0) * 100)])) },
      };
    case "exact":
      return { split_kind: "exact", split: { amounts: Object.fromEntries(ids.map((i) => [i, d.values[i] ?? 0])) } };
  }
}

/** Human message when the draft cannot be submitted, or null when it is valid. */
export function validateSplit(totalRial: number, memberIds: string[], d: SplitDraft): string | null {
  const ids = memberIds.filter((id) => d.included[id]);
  if (!ids.length) return "حداقل یک نفر را انتخاب کنید";
  if (d.mode === "percent" && ids.reduce((s, i) => s + Math.round((d.values[i] ?? 0) * 100), 0) !== 10_000)
    return "مجموع درصدها باید ۱۰۰ شود";
  if (d.mode === "exact" && ids.reduce((s, i) => s + (d.values[i] ?? 0), 0) !== totalRial)
    return "مجموع سهم‌ها با مبلغ کل برابر نیست";
  return null;
}
