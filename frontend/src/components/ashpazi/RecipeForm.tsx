"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { type Recipe, useIngredients, useRecipeActions } from "@/lib/api/hooks";
import { packLabel, type Unit } from "@/lib/ashpazi";
import { faNum, parseToman } from "@/lib/money";

interface Row { ingredient: string; qty: string }

/** Create a recipe, or edit `recipe` (same form). Quantities are typed in the ingredient's own unit. */
export function RecipeForm({ circleId, recipe, onClose }: { circleId: string; recipe?: Recipe; onClose: () => void }) {
  const { data: catalogue = [] } = useIngredients();
  const { save } = useRecipeActions(circleId);
  const [title, setTitle] = useState(recipe?.title ?? "");
  const [servings, setServings] = useState(String(recipe?.base_servings ?? 4));
  const [minutes, setMinutes] = useState(String(recipe?.minutes ?? 30));
  const [steps, setSteps] = useState(recipe?.steps ?? "");
  const [rows, setRows] = useState<Row[]>(recipe?.lines.map((l) => ({ ingredient: l.ingredient_id, qty: String(l.qty) })) ?? [{ ingredient: "", qty: "" }]);
  const [shown, setShown] = useState(false);
  const picked = rows.filter((r) => r.ingredient);
  const problem = !title.trim() ? "اسم غذا را بنویس" : !picked.length ? "حداقل یک ماده انتخاب کن" : new Set(picked.map((r) => r.ingredient)).size < picked.length ? "یک ماده را فقط یک بار بنویس" : picked.some((r) => !parseToman(r.qty)) ? "مقدار همه‌ی مواد را بنویس" : null;
  const unitOf = (id: string): Unit => (catalogue.find((i) => i.id === id)?.unit ?? "g") as Unit;
  const set = (i: number, patch: Partial<Row>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (problem) return setShown(true);
    save.mutate(
      { recipe: recipe?.id, body: { title, base_servings: parseToman(servings) || 4, minutes: parseToman(minutes) || 30, steps, lines: picked.map((r) => ({ ingredient: r.ingredient, qty: parseToman(r.qty) })) } },
      { onSuccess: onClose },
    );
  }

  return (
    <Sheet open onClose={onClose} title={recipe ? "ویرایش دستور پخت" : "دستور پخت جدید"}>
      <form onSubmit={submit} noValidate className="grid gap-4">
        <Field label="اسم غذا" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={80} autoFocus />
        <div className="grid grid-cols-2 gap-3">
          <Field label="برای چند نفر" inputMode="numeric" value={servings} onChange={(e) => setServings(String(parseToman(e.target.value) || ""))} />
          <Field label="چند دقیقه" inputMode="numeric" value={minutes} onChange={(e) => setMinutes(String(parseToman(e.target.value) || ""))} />
        </div>
        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-medium text-ink-soft">مواد لازم</legend>
          {rows.map((r, i) => (
            <div key={i} className="flex items-end gap-2">
              <label className="grid min-w-0 flex-1 gap-1 text-xs text-ink-soft">
                <span className="sr-only">ماده‌ی {faNum(i + 1)}</span>
                <select value={r.ingredient} onChange={(e) => set(i, { ingredient: e.target.value })} className="surface h-12 min-w-0 rounded-2xl px-3 text-base text-ink">
                  <option value="">ماده را انتخاب کن…</option>
                  {catalogue.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </label>
              <label className="grid w-28 gap-1 text-xs text-ink-soft">
                <span className="sr-only">مقدار ماده‌ی {faNum(i + 1)}</span>
                <input inputMode="numeric" value={r.qty ? faNum(Number(r.qty)) : ""} onChange={(e) => set(i, { qty: String(parseToman(e.target.value) || "") })} placeholder={unitOf(r.ingredient) === "piece" ? "عدد" : unitOf(r.ingredient) === "ml" ? "میلی‌لیتر" : "گرم"} className="surface h-12 rounded-2xl px-3 text-base text-ink" />
              </label>
              {rows.length > 1 && <button type="button" aria-label={`حذف ماده‌ی ${faNum(i + 1)}`} onClick={() => setRows(rows.filter((_, j) => j !== i))} className="grid size-12 shrink-0 place-items-center rounded-full text-coral-deep"><Icon name="trash" size={18} /></button>}
            </div>
          ))}
          {rows.length < 40 && <Button type="button" variant="surface" size="sm" className="justify-self-start" onClick={() => setRows([...rows, { ingredient: "", qty: "" }])}><Icon name="plus" size={16} /> ماده‌ی دیگر</Button>}
          {picked.length > 0 && <p className="text-xs text-ink-soft">قیمت‌ها {packLabel(unitOf(picked[0]!.ingredient))} و بر اساس نرخ روز حساب می‌شود.</p>}
        </fieldset>
        <label className="grid gap-1.5 text-sm font-medium text-ink-soft">طرز تهیه (اختیاری)
          <textarea value={steps} onChange={(e) => setSteps(e.target.value)} rows={3} maxLength={4000} className="surface rounded-2xl p-3 text-base text-ink outline-none focus:border-ink focus:ring-4 focus:ring-ink/10" />
        </label>
        {(save.error || (shown && problem)) && <p role="alert" className="text-sm text-coral-deep">{save.error?.message ?? problem}</p>}
        <Button type="submit" size="lg" loading={save.isPending}>{recipe ? "ذخیره" : "ثبت دستور"}</Button>
      </form>
    </Sheet>
  );
}
