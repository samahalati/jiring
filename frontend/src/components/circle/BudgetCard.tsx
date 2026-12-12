"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { ErrorState } from "@/components/ui/ErrorState";
import { Field } from "@/components/ui/Field";
import { CATEGORIES, categoryOf, Icon } from "@/components/ui/Icon";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { type BudgetRow, useBudgetActions, useBudgets } from "@/lib/api/hooks";
import { budgetLine, periodLabel } from "@/lib/budgets";
import { faNum, parseToman, toRial } from "@/lib/money";

const TONE = { ok: "bg-mint", warn: "bg-coral", over: "bg-coral-deep" } as const;

function Row({ r, canManage, onRemove }: { r: BudgetRow; canManage: boolean; onRemove: () => void }) {
  const cat = categoryOf(r.category);
  return (
    <div className="grid gap-1" data-testid={`budget-${r.category}`}>
      <p className="flex items-center gap-2 text-sm font-semibold"><Icon name={cat.icon} size={16} /> {cat.label}
        {r.state !== "ok" && <span className="rounded-full bg-coral/20 px-2 py-0.5 text-xs font-bold text-coral-deep">{r.state === "over" ? "تمام شد" : "رو به پایان"}</span>}
      </p>
      <div role="meter" aria-label={`بودجه‌ی ${cat.label}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.min(100, r.percent)} aria-valuetext={budgetLine(r)} className="h-2.5 overflow-hidden rounded-full bg-white/60">
        <div className={`h-full rounded-full transition-[width] duration-700 ${TONE[r.state]}`} style={{ width: `${Math.min(100, r.percent)}%` }} />
      </div>
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs text-ink-soft">{budgetLine(r)}</p>
        {canManage && <InlineConfirm label="حذف سقف" confirmLabel="حذف شود؟" onConfirm={onRemove} icon={<Icon name="trash" size={14} />} />}
      </div>
    </div>
  );
}

function SetBudget({ circleId, taken, onDone }: { circleId: string; taken: string[]; onDone: () => void }) {
  const { save } = useBudgetActions(circleId);
  const free = CATEGORIES.filter((c) => !taken.includes(c.id));
  const [category, setCategory] = useState(free[0]?.id ?? "food");
  const [amount, setAmount] = useState("");
  const toman = parseToman(amount);
  return (
    <form className="grid gap-3 border-t border-white/60 pt-3" onSubmit={(e) => { e.preventDefault(); save.mutate({ category: category as BudgetRow["category"], limit: toRial(toman) }, { onSuccess: onDone }); }}>
      <fieldset className="grid gap-2">
        <legend className="mb-1 text-sm font-medium text-ink-soft">برای کدام دسته؟</legend>
        <div className="flex flex-wrap gap-2">
          {free.map((c) => (
            <button type="button" key={c.id} aria-pressed={category === c.id} onClick={() => setCategory(c.id)} className="flex items-center gap-1.5 rounded-full border border-white/70 bg-white/60 px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white">
              <Icon name={c.icon} size={16} /> {c.label}
            </button>
          ))}
        </div>
      </fieldset>
      <Field label="سقف ماهانه (تومان)" inputMode="numeric" value={amount ? faNum(toman) : ""} onChange={(e) => setAmount(String(parseToman(e.target.value) || ""))} hint="وقتی خرج این ماه به ۸۰٪ و بعد ۱۰۰٪ برسد، همه خبردار می‌شوند." />
      {save.error && <p role="alert" className="text-sm text-coral-deep">{save.error.message}</p>}
      <div className="flex gap-2"><Button type="submit" disabled={toman <= 0} loading={save.isPending}>ثبت بودجه</Button><Button type="button" variant="ghost" onClick={onDone}>بستن</Button></div>
    </form>
  );
}

/** This Jalali month's budgets: progress per category; admins set and remove the limits. */
export function BudgetCard({ circleId, canManage }: { circleId: string; canManage: boolean }) {
  const { data, isLoading, error, refetch } = useBudgets(circleId);
  const { remove } = useBudgetActions(circleId);
  const [adding, setAdding] = useState(false);
  if (isLoading) return <div className="grid place-items-center py-6"><Dots /></div>;
  if (!data) return <ErrorState message={error?.message ?? "خطا"} onRetry={() => refetch()} />;
  if (!data.rows.length && !canManage) return null;
  const full = data.rows.length >= CATEGORIES.length;
  return (
    <section className="glass grid gap-3 rounded-3xl p-5" aria-label="بودجه‌ی ماه">
      <div className="flex items-center justify-between">
        <h2 className="display text-lg font-bold">بودجه‌ی {periodLabel(data.period)}</h2>
        {canManage && !adding && !full && <button onClick={() => setAdding(true)} className="inline-flex items-center gap-1 rounded-full bg-ink px-3 py-1.5 text-xs font-bold text-white"><Icon name="plus" size={14} /> بودجه</button>}
      </div>
      {!data.rows.length && !adding && <p className="text-sm text-ink-soft">برای هر دسته یک سقف ماهانه بگذار تا وقتی به آن نزدیک شدید خبردار شوید.</p>}
      {data.rows.map((r) => <Row key={r.category} r={r} canManage={canManage} onRemove={() => remove.mutate(r.category)} />)}
      {remove.error && <p role="alert" className="text-sm text-coral-deep">{remove.error.message}</p>}
      {adding && <SetBudget circleId={circleId} taken={data.rows.map((r) => r.category)} onDone={() => setAdding(false)} />}
    </section>
  );
}
