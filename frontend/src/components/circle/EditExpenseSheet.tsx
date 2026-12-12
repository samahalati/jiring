"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { CATEGORIES, Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { type Expense, type ExpenseIn, useChangeExpense } from "@/lib/api/hooks";
import { groupDigits, parseToman, toRial, toToman } from "@/lib/money";

/** Edit the basics of an expense. Who-paid and the split are kept as they were (only the total moves
 * the shares), so an edit is one small PATCH that is safe to queue offline. */
export function EditExpenseSheet({ circleId, expense, onClose }: { circleId: string; expense: Expense; onClose: () => void }) {
  const { edit } = useChangeExpense(circleId);
  const [description, setDescription] = useState(expense.description);
  const [amountText, setAmountText] = useState(groupDigits(toToman(expense.amount)));
  const [category, setCategory] = useState<string>(expense.category ?? "other");
  const exact = expense.split_kind === "exact"; // changing the total would leave exact shares not adding up
  const total = toRial(parseToman(amountText));
  const problem = total <= 0 ? "مبلغ را وارد کنید" : !description.trim() ? "توضیح را بنویسید" : null;
  const [show, setShow] = useState(false);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (problem) return setShow(true);
    const body: Partial<ExpenseIn> = {};
    if (description !== expense.description) body.description = description;
    if (total !== expense.amount) body.amount = total;
    if (category !== (expense.category ?? "other")) body.category = category as ExpenseIn["category"];
    if (!Object.keys(body).length) return onClose();
    edit.mutate({ expense: expense.id, body }, { onSuccess: onClose });
  }

  return (
    <Sheet open onClose={onClose} title="ویرایش هزینه">
      <form onSubmit={submit} className="grid gap-5">
        <Field label="مبلغ (تومان)" inputMode="numeric" value={amountText} disabled={exact} hint={exact ? "این هزینه با مبلغ دقیق تقسیم شده؛ برای تغییر مبلغ، آن را باطل و دوباره ثبت کن." : undefined}
          onChange={(e) => setAmountText(groupDigits(parseToman(e.target.value)))} />
        <Field label="بابت چی؟" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={120} />
        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-medium text-ink-soft">دسته‌بندی</legend>
          <div className="flex flex-wrap gap-2">
            {CATEGORIES.map((c) => (
              <button type="button" key={c.id} aria-pressed={category === c.id} onClick={() => setCategory(c.id)}
                className="flex items-center gap-1.5 rounded-full border border-white/70 bg-white/60 px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white">
                <Icon name={c.icon} size={16} /> {c.label}
              </button>
            ))}
          </div>
        </fieldset>
        {(edit.error || (show && problem)) && <p role="alert" className="text-sm text-coral-deep">{edit.error?.message ?? problem}</p>}
        <Button type="submit" size="lg" className="w-full" loading={edit.isPending}>ذخیره‌ی تغییرات</Button>
      </form>
    </Sheet>
  );
}
