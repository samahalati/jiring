"use client";
import { useState } from "react";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon } from "@/components/ui/Icon";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { type Member, type PantryItem, useIngredients, usePantry, usePantryActions, useRecipes } from "@/lib/api/hooks";
import { fmtQty, type Unit } from "@/lib/ashpazi";
import { daysUntil } from "@/lib/jdate";
import { faNum } from "@/lib/money";
import { MatchesView } from "./MatchesView";
import { PlanSheet } from "./PlanSheet";
import { PantrySheet } from "./PantrySheet";

type Scope = "mine" | "circle";

function Expiry({ iso }: { iso: string | null }) {
  if (!iso) return null;
  const d = daysUntil(iso);
  const [text, tone] = d < 0 ? ["منقضی شده", "bg-ink/15 text-ink"] : d <= 5 ? [d === 0 ? "امروز تمام می‌شود" : `${faNum(d)} روز مانده`, "bg-coral/20 text-coral-deep"] : [`${faNum(d)} روز مانده`, "bg-white/60 text-ink-soft"];
  return <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${tone}`}>{text}</span>;
}

/** "What do you have?" - tap ingredients in, see what you (or everyone) can cook right now. */
export function PantryView({ circleId, members, canEdit, days }: { circleId: string; members: Member[]; canEdit: boolean; days: string[] }) {
  const [scope, setScope] = useState<Scope>("mine");
  const [q, setQ] = useState("");
  const [sheet, setSheet] = useState<null | { ingredient: { id: string; name: string; unit: string }; item?: PantryItem }>(null);
  const [plan, setPlan] = useState<null | { recipeId: string; servings: number }>(null);
  const catalogue = useIngredients();
  const mine = usePantry(circleId, "mine");
  const list = usePantry(circleId, scope);
  const { remove } = usePantryActions(circleId);
  const recipes = useRecipes(circleId);
  const owned = new Map((mine.data ?? []).map((i) => [i.ingredient, i]));
  const name = (id: string) => members.find((m) => m.id === id)?.display_name ?? "؟";
  const suggestions = (catalogue.data ?? []).filter((i) => !q.trim() || i.name.includes(q.trim())).slice(0, q.trim() ? 12 : 8);

  return (
    <div className="grid gap-5">
      <div className="flex gap-2" role="group" aria-label="کدام آشپزخانه">
        {([["mine", "آشپزخانه‌ی من"], ["circle", "همه‌ی اعضا"]] as const).map(([id, label]) => (
          <button key={id} aria-pressed={scope === id} onClick={() => setScope(id)} className="glass rounded-full px-4 py-2 text-sm font-semibold transition active:scale-95 aria-pressed:bg-ink aria-pressed:text-white">{label}</button>
        ))}
      </div>

      {canEdit && scope === "mine" && (
        <section className="glass grid gap-3 rounded-3xl p-4" aria-label="افزودن ماده">
          <h3 className="display text-lg font-extrabold">چی تو خونه داری؟</h3>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="جستجوی ماده؛ مثلاً برنج، تخم‌مرغ…" aria-label="جستجوی ماده برای افزودن" className="h-11 rounded-full border border-white/70 bg-white/70 px-5 outline-none focus:ring-4 focus:ring-coral/25" />
          <div className="flex flex-wrap gap-2">
            {suggestions.map((i) => (
              <button key={i.id} onClick={() => setSheet({ ingredient: i, item: owned.get(i.id) })} aria-pressed={owned.has(i.id)} className="flex items-center gap-1.5 rounded-full border border-white/70 bg-white/60 px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:border-mint aria-pressed:bg-mint/15">
                <Icon name={owned.has(i.id) ? "check" : "plus"} size={14} /> {i.name}
              </button>
            ))}
            {!suggestions.length && <p className="text-sm text-ink-soft">ماده‌ای با این اسم پیدا نشد.</p>}
          </div>
        </section>
      )}

      <section aria-label="موجودی">
        {list.isLoading ? <div className="grid place-items-center py-8"><Dots /></div> : list.error && !list.data ? <ErrorState message={list.error.message} onRetry={() => list.refetch()} /> : !list.data?.length ? (
          <Empty title={scope === "mine" ? "آشپزخانه‌ات خالی است" : "کسی چیزی به اشتراک نگذاشته"} hint={scope === "mine" ? "چند ماده را از بالا انتخاب کن تا بگوییم چی می‌شود پخت." : undefined} />
        ) : (
          <ul className="grid grid-cols-1 gap-2">
            {list.data.map((i) => (
              <li key={i.id} className="glass flex items-center gap-3 rounded-2xl px-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{i.name} <span className="font-normal text-ink-soft">· {fmtQty(i.qty, i.unit as Unit)}</span></p>
                  <p className="flex flex-wrap items-center gap-1.5 text-xs text-ink-soft"><Expiry iso={i.expires_on} />{scope === "circle" && <span>{name(i.owner)}</span>}{scope === "mine" && !i.shared && <span>خصوصی</span>}</p>
                </div>
                {i.owner === members.find((m) => m.is_me)?.id && canEdit && (
                  <>
                    <button aria-label={`ویرایش ${i.name}`} onClick={() => setSheet({ ingredient: { id: i.ingredient, name: i.name, unit: i.unit }, item: i })} className="grid size-9 place-items-center rounded-full"><Icon name="edit" size={16} /></button>
                    <InlineConfirm icon={<Icon name="trash" size={14} />} label="حذف" confirmLabel="حذف شود؟" onConfirm={() => remove.mutate(i.id)} />
                  </>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="grid gap-2">
        <h3 className="display text-lg font-extrabold">{scope === "mine" ? "با آنچه داری چی می‌پزی؟" : "با آنچه همه دارید چی می‌پزید؟"}</h3>
        <MatchesView circleId={circleId} scope={scope} canEdit={canEdit} onPlan={(recipeId, servings) => setPlan({ recipeId, servings })} />
      </div>

      {sheet && <PantrySheet circleId={circleId} ingredient={sheet.ingredient} item={sheet.item} onClose={() => setSheet(null)} />}
      {plan && <PlanSheet circleId={circleId} days={days} recipe={recipes.data?.find((r) => r.id === plan.recipeId)} servings={plan.servings} onClose={() => setPlan(null)} />}
    </div>
  );
}
