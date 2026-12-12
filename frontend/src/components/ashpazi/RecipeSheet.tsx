"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { Sheet } from "@/components/ui/Sheet";
import { type Recipe, useRecipe, useRecipeActions } from "@/lib/api/hooks";
import { fmtQty, type Unit } from "@/lib/ashpazi";
import { faNum, formatToman } from "@/lib/money";
import { RecipeForm } from "./RecipeForm";

/** Detail with a servings stepper: every quantity and the cost rescale live from the server. */
export function RecipeSheet({ circleId, recipe, canEdit, onPlan, onClose }: { circleId: string; recipe: Recipe; canEdit: boolean; onPlan: (r: Recipe, servings: number) => void; onClose: () => void }) {
  const [servings, setServings] = useState(recipe.base_servings);
  const [editing, setEditing] = useState(false);
  const { remove } = useRecipeActions(circleId);
  const { data } = useRecipe(circleId, recipe.id, servings);
  const r = data ?? recipe;
  if (editing) return <RecipeForm circleId={circleId} recipe={recipe} onClose={() => { setEditing(false); onClose(); }} />;
  return (
    <Sheet open onClose={onClose} title={recipe.title}>
      <div className="grid gap-4">
        <p className="text-sm text-ink-soft">{faNum(recipe.minutes)} دقیقه · پایه‌ی دستور {faNum(recipe.base_servings)} نفر{recipe.is_public && " · دستور عمومی"}</p>
        <div className="flex items-center justify-between rounded-2xl bg-white/60 p-2">
          <button aria-label="کمتر" disabled={servings <= 1} onClick={() => setServings(servings - 1)} className="grid size-11 place-items-center rounded-full bg-white text-xl font-bold disabled:opacity-40">−</button>
          <p aria-live="polite" className="text-center"><span className="display text-2xl font-extrabold">{faNum(servings)}</span> <span className="text-sm text-ink-soft">نفر</span></p>
          <button aria-label="بیشتر" disabled={servings >= 100} onClick={() => setServings(servings + 1)} className="grid size-11 place-items-center rounded-full bg-white text-xl font-bold disabled:opacity-40">+</button>
        </div>
        <div className="grid grid-cols-2 gap-3 text-center" aria-live="polite">
          <div className="glass rounded-2xl p-3"><p className="text-xs text-ink-soft">جمع هزینه</p><p className="font-bold">{formatToman(r.total)}</p></div>
          <div className="glass rounded-2xl p-3"><p className="text-xs text-ink-soft">هر نفر</p><p className="font-bold text-coral-deep">{formatToman(r.per_serving)}</p></div>
        </div>
        <ul className="grid gap-1.5" aria-label="مواد لازم">
          {r.lines.map((l) => (
            <li key={l.ingredient_id} className="flex items-center justify-between gap-3 text-sm">
              <span>{l.name} <span className="text-ink-soft">· {fmtQty(l.qty, l.unit as Unit)}</span></span>
              <span className="tabular-nums">{l.price == null ? "قیمت ندارد" : formatToman(l.cost)}</span>
            </li>
          ))}
        </ul>
        {r.missing.length > 0 && <p role="note" className="rounded-2xl bg-coral/15 px-3 py-2 text-xs text-coral-deep">قیمت {r.missing.join("، ")} ثبت نشده؛ هزینه‌ی واقعی کمی بیشتر است.</p>}
        {recipe.steps && <p className="whitespace-pre-line text-sm leading-7">{recipe.steps}</p>}
        <div className="flex flex-wrap items-center gap-2">
          {canEdit && <Button onClick={() => onPlan(r, servings)}><Icon name="calendar" size={16} /> به برنامه اضافه کن</Button>}
          {canEdit && !recipe.is_public && <Button variant="glass" onClick={() => setEditing(true)}><Icon name="edit" size={16} /> ویرایش</Button>}
          {canEdit && !recipe.is_public && <InlineConfirm icon={<Icon name="trash" size={14} />} label="حذف" confirmLabel="بله، حذف شود" onConfirm={() => remove.mutate(recipe.id, { onSuccess: onClose })} />}
        </div>
        {remove.error && <p role="alert" className="text-sm text-coral-deep">{remove.error.message}</p>}
      </div>
    </Sheet>
  );
}
