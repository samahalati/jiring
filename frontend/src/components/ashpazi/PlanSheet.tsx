"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Sheet } from "@/components/ui/Sheet";
import { type Recipe, usePlanActions, useRecipes } from "@/lib/api/hooks";
import { jalaliShort } from "@/lib/jalali";
import { faNum, formatToman } from "@/lib/money";

const chip = "flex items-center gap-1.5 rounded-full border border-white/70 bg-white/60 px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white";
export const MEALS = [{ id: "lunch", label: "ناهار" }, { id: "dinner", label: "شام" }] as const;

/** Put a recipe into a day+meal slot (re-planning a taken slot replaces it). */
export function PlanSheet({ circleId, days, day, meal, recipe, servings, onClose }: { circleId: string; days: string[]; day?: string; meal?: "lunch" | "dinner"; recipe?: Recipe; servings?: number; onClose: () => void }) {
  const { data: recipes = [] } = useRecipes(circleId);
  const { put } = usePlanActions(circleId);
  const [d, setD] = useState(day ?? days[0]!);
  const [m, setM] = useState<"lunch" | "dinner">(meal ?? "dinner");
  const [rid, setRid] = useState(recipe?.id ?? "");
  const [n, setN] = useState(servings ?? recipe?.base_servings ?? 4);
  const chosen = recipes.find((r) => r.id === rid) ?? recipe;
  return (
    <Sheet open onClose={onClose} title="چی بپزیم؟">
      <form noValidate className="grid gap-4" onSubmit={(e) => { e.preventDefault(); if (rid) put.mutate({ day: d, meal: m, recipe: rid, servings: n }, { onSuccess: onClose }); }}>
        <label className="grid gap-1.5 text-sm font-medium text-ink-soft">غذا
          <select value={rid} onChange={(e) => { setRid(e.target.value); setN(recipes.find((r) => r.id === e.target.value)?.base_servings ?? n); }} className="glass h-12 rounded-2xl px-3 text-base text-ink">
            <option value="">انتخاب کن…</option>
            {recipes.map((r) => <option key={r.id} value={r.id}>{r.title} · {formatToman(r.per_serving)} نفری</option>)}
          </select>
        </label>
        <div className="flex gap-2 overflow-x-auto pb-1" role="group" aria-label="روز">
          {days.map((x) => <button type="button" key={x} aria-pressed={d === x} onClick={() => setD(x)} className={`${chip} shrink-0`}>{jalaliShort(x)}</button>)}
        </div>
        <div className="flex gap-2" role="group" aria-label="وعده">
          {MEALS.map((x) => <button type="button" key={x.id} aria-pressed={m === x.id} onClick={() => setM(x.id)} className={chip}>{x.label}</button>)}
        </div>
        <div className="flex items-center justify-between rounded-2xl bg-white/60 p-2">
          <button type="button" aria-label="کمتر" disabled={n <= 1} onClick={() => setN(n - 1)} className="grid size-11 place-items-center rounded-full bg-white text-xl font-bold disabled:opacity-40">−</button>
          <p aria-live="polite"><span className="display text-2xl font-extrabold">{faNum(n)}</span> <span className="text-sm text-ink-soft">نفر</span></p>
          <button type="button" aria-label="بیشتر" disabled={n >= 100} onClick={() => setN(n + 1)} className="grid size-11 place-items-center rounded-full bg-white text-xl font-bold disabled:opacity-40">+</button>
        </div>
        {chosen && <p className="text-xs text-ink-soft">حدود {formatToman(chosen.per_serving * n)} برای {faNum(n)} نفر</p>}
        {put.error && <p role="alert" className="text-sm text-coral-deep">{put.error.message}</p>}
        <Button type="submit" size="lg" disabled={!rid} loading={put.isPending}>ثبت در برنامه</Button>
      </form>
    </Sheet>
  );
}
