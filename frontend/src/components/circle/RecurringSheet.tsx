"use client";
import { useState } from "react";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { CATEGORIES, Icon } from "@/components/ui/Icon";
import { JalaliDate } from "@/components/ui/JalaliDate";
import { Sheet } from "@/components/ui/Sheet";
import { type Member, type RecurringIn, useAddRecurring } from "@/lib/api/hooks";
import { todayIso } from "@/lib/jdate";
import { faNum, formatToman, groupDigits, parseToman, toRial } from "@/lib/money";
import { clampEvery } from "@/lib/recurring";

const UNITS = [{ id: "day", label: "روز" }, { id: "week", label: "هفته" }, { id: "month", label: "ماه" }] as const;
const CALS = [{ id: "jalali", label: "شمسی" }, { id: "gregorian", label: "میلادی" }] as const;
const seg = "h-9 rounded-full text-sm font-semibold transition aria-selected:bg-ink aria-selected:text-white";

/** The user picks the rhythm: every N days / weeks / months, and for months which calendar's day counts. */
export function RecurringSheet({ circleId, members, open, onClose }: { circleId: string; members: Member[]; open: boolean; onClose: () => void }) {
  const add = useAddRecurring(circleId);
  const me = members.find((m) => m.is_me);
  const [description, setDescription] = useState("");
  const [amountText, setAmountText] = useState("");
  const [category, setCategory] = useState("bills");
  const [payer, setPayer] = useState(me?.id ?? "");
  const [included, setIncluded] = useState<Record<string, boolean>>(() => Object.fromEntries(members.map((m) => [m.id, true])));
  const [unit, setUnit] = useState<RecurringIn["unit"]>("month");
  const [every, setEvery] = useState(1);
  const [calendar, setCalendar] = useState<NonNullable<RecurringIn["calendar"]>>("jalali");
  const [firstDue, setFirstDue] = useState(todayIso());
  const [showProblem, setShowProblem] = useState(false);

  const total = toRial(parseToman(amountText));
  const who = members.filter((m) => included[m.id]).map((m) => m.id);
  const problem = total <= 0 ? "مبلغ را وارد کنید" : !description.trim() ? "توضیح را بنویسید" : !who.length ? "حداقل یک نفر در تقسیم باشد" : null;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (problem) return setShowProblem(true);
    add.mutate(
      { description, amount: total, first_due: firstDue, unit, every, calendar, category: category as RecurringIn["category"], paid_by: payer || me?.id, split_kind: "equal", split: { members: who } },
      { onSuccess: () => { setDescription(""); setAmountText(""); onClose(); } },
    );
  }

  return (
    <Sheet open={open} onClose={onClose} title="هزینه‌ی تکرارشونده">
      <form onSubmit={submit} className="grid gap-5">
        <Field label="مبلغ هر بار (تومان)" inputMode="numeric" placeholder="۶٬۰۰۰٬۰۰۰" value={amountText} onChange={(e) => setAmountText(groupDigits(parseToman(e.target.value)))} autoFocus />
        <Field label="بابت چی؟" placeholder="اجاره، اینترنت، شارژ ساختمان…" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={120} />

        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-medium text-ink-soft">هر چند وقت یک بار؟</legend>
          <div className="grid grid-cols-[5rem_1fr] items-center gap-3">
            <input aria-label="هر چند تا" inputMode="numeric" dir="ltr" value={faNum(every)} onChange={(e) => setEvery(clampEvery(parseToman(e.target.value), unit))}
              className="h-12 rounded-2xl border border-white/70 bg-white/80 px-3 text-center text-base text-ink outline-none focus:border-coral focus:ring-4 focus:ring-coral/25" />
            <div role="tablist" aria-label="واحد" className="grid grid-cols-3 gap-1 rounded-full bg-white/50 p-1">
              {UNITS.map((u) => (
                <button type="button" role="tab" key={u.id} aria-selected={unit === u.id} onClick={() => { setUnit(u.id); setEvery((n) => clampEvery(n, u.id)); }} className={seg}>{u.label}</button>
              ))}
            </div>
          </div>
          {unit === "month" && (
            <div role="tablist" aria-label="تقویم" className="grid grid-cols-2 gap-1 rounded-full bg-white/50 p-1">
              {CALS.map((c) => (
                <button type="button" role="tab" key={c.id} aria-selected={calendar === c.id} onClick={() => setCalendar(c.id)} className={seg}>ماه {c.label}</button>
              ))}
            </div>
          )}
        </fieldset>

        <JalaliDate label="اولین بار کی؟" value={firstDue} onChange={setFirstDue} />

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
          چه کسی پرداخت می‌کند؟
          <select value={payer} onChange={(e) => setPayer(e.target.value)} className="h-12 rounded-2xl border border-white/70 bg-white/80 px-4 text-base text-ink">
            {members.map((m) => <option key={m.id} value={m.id}>{m.display_name}{m.is_me ? " (من)" : ""}</option>)}
          </select>
        </label>

        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-medium text-ink-soft">بین چه کسانی مساوی تقسیم شود؟</legend>
          <ul className="grid gap-2">
            {members.map((m) => (
              <li key={m.id} className="flex items-center gap-3 rounded-2xl bg-white/50 px-3 py-2">
                <input type="checkbox" checked={!!included[m.id]} onChange={(e) => setIncluded({ ...included, [m.id]: e.target.checked })} aria-label={`${m.display_name} در تقسیم باشد`} className="size-5 accent-[#ff4f70]" />
                <Avatar name={m.display_name} size={30} />
                <span className="flex-1 truncate text-sm font-medium">{m.display_name}</span>
              </li>
            ))}
          </ul>
        </fieldset>

        {(add.error || (showProblem && problem)) && <p role="alert" className="text-sm text-coral-deep">{add.error?.message ?? problem}</p>}
        <div className="sticky -bottom-5 -mx-1 bg-gradient-to-t from-white/90 via-white/70 to-transparent px-1 pb-1 pt-4 sm:-bottom-7">
          <Button type="submit" size="lg" className="w-full" loading={add.isPending}>{total > 0 ? `ثبت ${formatToman(total)} تکرارشونده` : "ثبت"}</Button>
        </div>
      </form>
    </Sheet>
  );
}
