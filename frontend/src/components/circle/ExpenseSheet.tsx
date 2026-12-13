"use client";
import { useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Avatar } from "@/components/ui/Avatar";
import { Field } from "@/components/ui/Field";
import { CATEGORIES, Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { type ExpenseIn, type Member, useAddExpense } from "@/lib/api/hooks";
import { faNum, formatToman, groupDigits, parseToman, toRial } from "@/lib/money";
import { previewSplit, type SplitDraft, type SplitMode, toPayload, validateSplit } from "@/lib/splits";
import { todayIso } from "@/lib/jdate";

const MODES: { id: SplitMode; label: string; unit: string }[] = [
  { id: "equal", label: "مساوی", unit: "" },
  { id: "shares", label: "سهمی", unit: "سهم" },
  { id: "percent", label: "درصدی", unit: "٪" },
  { id: "exact", label: "مبلغ دقیق", unit: "تومان" },
];

export function ExpenseSheet({ circleId, members, open, onClose, day }: { circleId: string; members: Member[]; open: boolean; onClose: () => void; day?: string }) {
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
  const amountErr = total <= 0 ? "مبلغ را وارد کنید" : null;
  const descErr = !description.trim() ? "توضیح را بنویسید، مثلاً شام یا بنزین" : null;
  const splitErr = validateSplit(total, ids, draft);
  const problem = amountErr ?? descErr ?? splitErr;
  const picked = ids.filter((i) => draft.included[i]);
  const sum = picked.reduce((s, i) => s + (draft.values[i] ?? 0), 0);
  const left = draft.mode === "percent" ? 100 - sum : draft.mode === "exact" ? total - sum : null; // what is still unassigned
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
      spent_on: day ?? todayIso(),
      paid_by: [{ member: payer || (me?.id ?? ""), amount: total }],
      ...toPayload(total, ids, draft),
    };
    add.mutate(body, { onSuccess: () => { setDescription(""); setAmountText(""); onClose(); } });
  }

  return (
    <Sheet open={open} onClose={onClose} title="هزینه‌ی جدید">
      <form onSubmit={submit} className="grid gap-5">
        <Field label="مبلغ (تومان)" inputMode="numeric" enterKeyHint="next" placeholder="۱۲۵٬۰۰۰" value={amountText} onChange={(e) => setAmountText(groupDigits(parseToman(e.target.value)))} error={showProblem ? amountErr : null} autoFocus />
        <Field label="بابت چی؟" placeholder="شام، بنزین، ویلا…" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={120} error={showProblem ? descErr : null} />

        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-medium text-ink-soft">دسته‌بندی</legend>
          <div className="flex flex-wrap gap-2">
            {CATEGORIES.map((c) => (
              <button type="button" key={c.id} aria-pressed={category === c.id} onClick={() => setCategory(c.id)}
                className="flex items-center gap-1.5 rounded-full border border-line bg-sunken px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white">
                <Icon name={c.icon} size={16} /> {c.label}
              </button>
            ))}
          </div>
        </fieldset>

        <label className="grid gap-1.5 text-sm font-medium text-ink-soft">
          چه کسی پرداخت کرد؟
          <select value={payer} onChange={(e) => setPayer(e.target.value)} className="h-12 rounded-xl border border-line bg-white px-4 text-base text-ink">
            {members.map((m) => <option key={m.id} value={m.id}>{m.display_name}{m.is_me ? " (من)" : ""}</option>)}
          </select>
        </label>

        <fieldset className="grid gap-3">
          <legend className="mb-1 text-sm font-medium text-ink-soft">چطور تقسیم شود؟</legend>
          <div role="tablist" className="grid grid-cols-4 gap-1 rounded-full bg-sunken p-1">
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
                <li key={m.id}><label className="flex min-h-12 cursor-pointer items-center gap-3 rounded-2xl bg-sunken px-3 py-2">
                  <input type="checkbox" checked={on} onChange={(e) => patch({ included: { ...draft.included, [m.id]: e.target.checked } })} aria-label={`${m.display_name} در تقسیم باشد`} className="size-6 accent-[#b5105f]" />
                  <Avatar name={m.display_name} size={30} />
                  <span className="flex-1 truncate text-sm font-medium">{m.display_name}</span>
                  {on && draft.mode !== "equal" && (
                    <span className="flex items-center gap-1 text-xs text-ink-soft">
                      <input inputMode="numeric" dir="ltr" aria-label={`مقدار ${m.display_name}`} value={draft.values[m.id] ? groupDigits((draft.values[m.id] as number) / (draft.mode === "exact" ? 10 : 1)) : ""}
                        onChange={(e) => { const n = parseToman(e.target.value); setValue(m.id, draft.mode === "exact" ? toRial(n) : n); }}
                        placeholder={draft.mode === "shares" ? "۱" : "۰"} className="h-10 w-24 rounded-xl border border-line bg-white px-2 text-center text-ink" />
                      {unit}
                    </span>
                  )}
                  <span className="w-28 text-end text-xs font-semibold tabular-nums">{on ? formatToman(shares[m.id] ?? 0) : "—"}</span>
                </label></li>
              );
            })}
          </ul>
          {left !== null && total > 0 && (
            <p role="status" className={`text-sm font-semibold ${left === 0 ? "text-mint" : "text-ink-soft"}`}>
              {left === 0 ? "تقسیم کامل است" : left > 0 ? `هنوز ${draft.mode === "percent" ? `${faNum(left)}٪` : formatToman(left)} تقسیم نشده` : `${draft.mode === "percent" ? `${faNum(-left)}٪` : formatToman(-left)} بیشتر از مجموع است`}
            </p>
          )}
        </fieldset>

        {(add.error || (showProblem && splitErr && !amountErr && !descErr)) && <p role="alert" className="text-sm text-bad">{add.error?.message ?? splitErr}</p>}
        <div className="sticky -bottom-5 -mx-1 bg-gradient-to-t from-white via-white/90 to-transparent px-1 pb-1 pt-4 sm:-bottom-7">
          <Button type="submit" size="lg" className="w-full" loading={add.isPending}>
            {total > 0 ? `ثبت ${formatToman(total)}` : "ثبت هزینه"}
          </Button>
        </div>
      </form>
    </Sheet>
  );
}
