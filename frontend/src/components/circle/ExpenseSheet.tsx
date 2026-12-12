"use client";
import { useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Avatar } from "@/components/ui/Avatar";
import { Field } from "@/components/ui/Field";
import { CATEGORIES, Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { type ExpenseIn, type Member, useAddExpense } from "@/lib/api/hooks";
import { formatToman, groupDigits, parseToman, toRial } from "@/lib/money";
import { previewSplit, type SplitDraft, type SplitMode, toPayload, validateSplit } from "@/lib/splits";
import { todayIso } from "@/lib/jalali";

const MODES: { id: SplitMode; label: string; unit: string }[] = [
  { id: "equal", label: "مساوی", unit: "" },
  { id: "shares", label: "سهمی", unit: "سهم" },
  { id: "percent", label: "درصدی", unit: "٪" },
  { id: "exact", label: "مبلغ دقیق", unit: "تومان" },
];

export function ExpenseSheet({ circleId, members, open, onClose }: { circleId: string; members: Member[]; open: boolean; onClose: () => void }) {
  const me = members.find((m) => m.is_me);
  const ids = useMemo(() => members.map((m) => m.id), [members]);
  const add = useAddExpense(circleId);

  const [description, setDescription] = useState("");
  const [amountText, setAmountText] = useState("");
  const [category, setCategory] = useState("food");
  const [payer, setPayer] = useState(me?.id ?? "");
  const [draft, setDraft] = useState<SplitDraft>({ mode: "equal", included: Object.fromEntries(ids.map((i) => [i, true])), values: {} });

  const [showProblem, setShowProblem] = useState(false);
  const total = toRial(parseToman(amountText));
  const shares = previewSplit(total, ids, draft);
  const problem = total <= 0 ? "مبلغ را وارد کنید" : !description.trim() ? "توضیح را بنویسید" : validateSplit(total, ids, draft);
  const patch = (p: Partial<SplitDraft>) => setDraft((d) => ({ ...d, ...p }));
  const setValue = (id: string, v: number) => setDraft((d) => ({ ...d, values: { ...d.values, [id]: v } }));
  const unit = MODES.find((m) => m.id === draft.mode)?.unit;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (problem) return setShowProblem(true);
    const body: ExpenseIn = {
      description,
      amount: total,
      category: category as ExpenseIn["category"],
      spent_on: todayIso(),
      paid_by: [{ member: payer || (me?.id ?? ""), amount: total }],
      ...toPayload(total, ids, draft),
    };
    add.mutate(body, { onSuccess: () => { setDescription(""); setAmountText(""); onClose(); } });
  }

  return (
    <Sheet open={open} onClose={onClose} title="هزینه‌ی جدید">
      <form onSubmit={submit} className="grid gap-5">
        <div className="grid grid-cols-[1fr_auto] gap-3">
          <Field label="مبلغ (تومان)" inputMode="numeric" placeholder="۱۲۵٬۰۰۰" value={amountText} onChange={(e) => setAmountText(groupDigits(parseToman(e.target.value)))} autoFocus />
        </div>
        <Field label="بابت چی؟" placeholder="شام، بنزین، ویلا…" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={120} />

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

        <label className="grid gap-1.5 text-sm font-medium text-ink-soft">
          چه کسی پرداخت کرد؟
          <select value={payer} onChange={(e) => setPayer(e.target.value)} className="h-12 rounded-2xl border border-white/70 bg-white/80 px-4 text-base text-ink">
            {members.map((m) => <option key={m.id} value={m.id}>{m.display_name}{m.is_me ? " (من)" : ""}</option>)}
          </select>
        </label>

        <fieldset className="grid gap-3">
          <legend className="mb-1 text-sm font-medium text-ink-soft">چطور تقسیم شود؟</legend>
          <div role="tablist" className="grid grid-cols-4 gap-1 rounded-full bg-white/50 p-1">
            {MODES.map((m) => (
              <button type="button" role="tab" key={m.id} aria-selected={draft.mode === m.id} onClick={() => patch({ mode: m.id, values: {} })}
                className="h-9 rounded-full text-sm font-semibold transition aria-selected:bg-ink aria-selected:text-white">
                {m.label}
              </button>
            ))}
          </div>
          <ul className="grid gap-2">
            {members.map((m) => {
              const on = !!draft.included[m.id];
              return (
                <li key={m.id} className="flex items-center gap-3 rounded-2xl bg-white/50 px-3 py-2">
                  <input type="checkbox" checked={on} onChange={(e) => patch({ included: { ...draft.included, [m.id]: e.target.checked } })} aria-label={`${m.display_name} در تقسیم باشد`} className="size-5 accent-[#ff4f70]" />
                  <Avatar name={m.display_name} size={30} />
                  <span className="flex-1 truncate text-sm font-medium">{m.display_name}</span>
                  {on && draft.mode !== "equal" && (
                    <label className="flex items-center gap-1 text-xs text-ink-soft">
                      <input inputMode="numeric" dir="ltr" aria-label={`مقدار ${m.display_name}`} value={draft.values[m.id] ? groupDigits((draft.values[m.id] as number) / (draft.mode === "exact" ? 10 : 1)) : ""}
                        onChange={(e) => { const n = parseToman(e.target.value); setValue(m.id, draft.mode === "exact" ? toRial(n) : n); }}
                        placeholder={draft.mode === "shares" ? "۱" : "۰"} className="h-9 w-24 rounded-xl border border-white/70 bg-white/80 px-2 text-center text-ink" />
                      {unit}
                    </label>
                  )}
                  <span className="w-28 text-end text-xs font-semibold tabular-nums">{on ? formatToman(shares[m.id] ?? 0) : "—"}</span>
                </li>
              );
            })}
          </ul>
        </fieldset>

        {(add.error || (showProblem && problem)) && <p role="alert" className="text-sm text-coral-deep">{add.error?.message ?? problem}</p>}
        <div className="sticky -bottom-5 -mx-1 bg-gradient-to-t from-white/90 via-white/70 to-transparent px-1 pb-1 pt-4 sm:-bottom-7">
          <Button type="submit" size="lg" className="w-full" loading={add.isPending}>
            {total > 0 ? `ثبت ${formatToman(total)}` : "ثبت هزینه"}
          </Button>
        </div>
      </form>
    </Sheet>
  );
}
