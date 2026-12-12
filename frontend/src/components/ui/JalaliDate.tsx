"use client";
import { useId } from "react";
import { faNum } from "@/lib/money";
import { fromParts, jalaliYear, MONTHS, monthLength, toParts } from "@/lib/jdate";

const sel = "h-12 min-w-0 rounded-xl border border-line bg-white px-3 text-base text-ink outline-none focus:border-coral focus:border-ink focus:ring-4 focus:ring-ink/10";

/** Persian date picker (day / month / year) that speaks ISO to its parent. No calendar popup to
 * fight with on mobile, and no Latin digits anywhere. */
export function JalaliDate({ label, value, onChange, min, error }: { label: string; value: string; onChange: (iso: string) => void; min?: string; error?: string | null }) {
  const id = useId();
  const p = toParts(value);
  const y0 = jalaliYear(min ?? value) - 1;
  const years = Array.from({ length: 6 }, (_, i) => y0 + i);
  const set = (patch: Partial<typeof p>) => onChange(fromParts({ ...p, ...patch }));
  return (
    <fieldset className="grid min-w-0 gap-1.5" aria-describedby={error ? `${id}-e` : undefined}>
      <legend className="mb-1.5 text-sm font-medium text-ink-soft">{label}</legend>
      <div className="grid grid-cols-[4.5rem_minmax(0,1fr)_5.5rem] gap-2">
        <select aria-label={`${label}: روز`} className={sel} value={p.d} onChange={(e) => set({ d: +e.target.value })}>
          {Array.from({ length: monthLength(p.y, p.m) }, (_, i) => <option key={i} value={i + 1}>{faNum(i + 1)}</option>)}
        </select>
        <select aria-label={`${label}: ماه`} className={sel} value={p.m} onChange={(e) => set({ m: +e.target.value })}>
          {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
        </select>
        <select aria-label={`${label}: سال`} className={sel} value={p.y} onChange={(e) => set({ y: +e.target.value })}>
          {years.map((y) => <option key={y} value={y}>{faNum(y).replace(/٬/g, "")}</option>)}
        </select>
      </div>
      {error && <p id={`${id}-e`} className="text-xs text-coral-deep">{error}</p>}
    </fieldset>
  );
}
