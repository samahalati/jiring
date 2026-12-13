"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon } from "@/components/ui/Icon";
import { type Recipe, type RecipeDraft, useImportCapabilities, useRecipes } from "@/lib/api/hooks";
import { faNum, formatToman, toRial } from "@/lib/money";
import { ImportSheet } from "./ImportSheet";
import { PlanSheet } from "./PlanSheet";
import { RecipeForm } from "./RecipeForm";
import { RecipeSheet } from "./RecipeSheet";

const BUDGETS = [50_000, 100_000, 200_000]; // Toman per person

/** "What can we cook for under X?" — cheapest first, filtered by today's price per serving. */
export function RecipesView({ circleId, canEdit, days }: { circleId: string; canEdit: boolean; days: string[] }) {
  const [q, setQ] = useState("");
  const [budget, setBudget] = useState<number>();
  const { data, isLoading, error, refetch } = useRecipes(circleId, { q: q || undefined, max_per_serving: budget ? toRial(budget) : undefined });
  const [open, setOpen] = useState<Recipe | null>(null);
  const [adding, setAdding] = useState(false);
  const [importing, setImporting] = useState(false);
  const [draft, setDraft] = useState<RecipeDraft>();
  const caps = useImportCapabilities(circleId).data;
  const [plan, setPlan] = useState<{ recipe: Recipe; servings: number } | null>(null);
  return (
    <section className="grid gap-3">
      <div className="flex items-center gap-2">
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="جستجوی غذا" aria-label="جستجوی غذا" className="surface h-11 min-w-0 flex-1 rounded-full px-5 outline-none focus:border-ink focus:ring-4 focus:ring-ink/10" />
        {canEdit && caps?.enabled && <Button variant="surface" onClick={() => setImporting(true)} aria-label="خواندن دستور از وب">از وب</Button>}
        {canEdit && <Button variant="surface" onClick={() => setAdding(true)} aria-label="دستور جدید"><Icon name="plus" size={18} /></Button>}
      </div>
      <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1" role="group" aria-label="بودجه‌ی هر نفر">
        {[undefined, ...BUDGETS].map((b) => (
          <button key={b ?? "all"} aria-pressed={budget === b} onClick={() => setBudget(b)} className="surface shrink-0 rounded-full px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:bg-ink aria-pressed:text-white">
            {b ? `تا نفری ${faNum(b)} تومان` : "همه"}
          </button>
        ))}
      </div>
      {isLoading ? <div className="grid place-items-center py-12"><Dots /></div> : error && !data ? <ErrorState message={error.message} onRetry={() => refetch()} /> : !data?.length ? (
        <Empty title="غذایی پیدا نشد" hint={budget ? "بودجه را بالاتر ببر یا فیلتر را بردار." : undefined} />
      ) : (
        <ul className="grid gap-2.5">
          {data.map((r, i) => (
            <li key={r.id} className="animate-rise" style={{ animationDelay: `${Math.min(i, 8) * 40}ms` }}>
              <button onClick={() => setOpen(r)} className="surface flex w-full items-center gap-3 rounded-3xl p-4 text-start">
                <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-sunken text-ink"><Icon name="pot" /></span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-semibold">{r.title}</span>
                  <span className="block truncate text-xs text-ink-soft">{faNum(r.minutes)} دقیقه · {faNum(r.lines.length)} ماده{r.missing.length > 0 && " · قیمت ناقص"}</span>
                </span>
                <span className="text-end"><span className="block font-bold tabular-nums">{formatToman(r.per_serving)}</span><span className="block text-xs text-ink-soft">برای هر نفر</span></span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {open && <RecipeSheet circleId={circleId} recipe={open} canEdit={canEdit} onClose={() => setOpen(null)} onPlan={(recipe, servings) => { setOpen(null); setPlan({ recipe, servings }); }} />}
      {adding && <RecipeForm circleId={circleId} onClose={() => setAdding(false)} />}
      {importing && <ImportSheet circleId={circleId} canSearch={!!caps?.can_search} onClose={() => setImporting(false)} onDraft={(d) => { setImporting(false); setDraft(d); }} />}
      {draft && <RecipeForm circleId={circleId} draft={draft} onClose={() => setDraft(undefined)} />}
      {plan && <PlanSheet circleId={circleId} days={days} recipe={plan.recipe} servings={plan.servings} onClose={() => setPlan(null)} />}
    </section>
  );
}
