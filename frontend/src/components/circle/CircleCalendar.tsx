"use client";
import Link from "next/link";
import { useState } from "react";
import { ExpenseSheet } from "@/components/circle/ExpenseSheet";
import { PlanSheet } from "@/components/ashpazi/PlanSheet";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { ErrorState } from "@/components/ui/ErrorState";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { type CalendarDay, type Member, useCalendarActions, useCalendarMonth } from "@/lib/api/hooks";
import { dayLabel, isEmpty, MARKS, marksOf, shiftMonth, spendLine, WEEKDAYS } from "@/lib/calendar";
import { toFa } from "@/lib/digits";
import { todayIso, toParts } from "@/lib/jdate";
import { faNum } from "@/lib/money";
import { can } from "@/lib/rbac";
import { MEAL_LABEL } from "@/lib/today";

const cell = "relative flex min-h-[3.5rem] flex-col items-center gap-1 rounded-xl pt-2 text-sm font-bold transition active:scale-95 hover:bg-sunken";

/** The whole Jalali month at a glance. Tapping a day opens it: what is on it, and what you can add. */
export function CircleCalendar({ circleId, members }: { circleId: string; members: Member[] }) {
  const today = todayIso();
  const now = toParts(today);
  const [[year, month], setView] = useState<[number, number]>([now.y, now.m]);
  const [open, setOpen] = useState<CalendarDay | null>(null);
  const [adding, setAdding] = useState<"expense" | "meal" | null>(null);
  const { data, isLoading, error, refetch, isPlaceholderData } = useCalendarMonth(circleId, year, month);
  const go = (delta: number) => setView(([y, m]) => shiftMonth(y, m, delta));
  const atNow = year === now.y && month === now.m;
  // Keep the sheet pointing at fresh data: after adding a note the cell re-renders from the cache.
  const current = open && data?.days.find((d) => d.date === open.date);

  return (
    <section className="surface grid gap-3 rounded-2xl p-3 sm:p-4" aria-label="تقویم ماه">
      <div className="flex items-center justify-between gap-2">
        <button onClick={() => go(-1)} aria-label="ماه قبل" className="grid size-11 place-items-center rounded-xl text-ink-soft transition hover:bg-sunken hover:text-ink"><Icon name="back" size={18} /></button>
        <div className="flex min-w-0 items-center gap-2">
          <h2 className="display truncate text-lg" aria-live="polite">{data ? `${data.month_name} ${toFa(String(year))}` : "…"}</h2>
          {!atNow && <button onClick={() => setView([now.y, now.m])} className="rounded-full bg-brand-tint px-3 py-1 text-xs font-bold text-brand-deep">امروز</button>}
        </div>
        <button onClick={() => go(1)} aria-label="ماه بعد" className="grid size-11 place-items-center rounded-xl text-ink-soft transition hover:bg-sunken hover:text-ink"><Icon name="back" size={18} className="rotate-180" /></button>
      </div>

      {error && !data ? <ErrorState message={error.message} onRetry={() => refetch()} /> : !data ? <div className="grid place-items-center py-16"><Dots /></div> : (
        <>
          <div className={`grid grid-cols-7 gap-1 ${isPlaceholderData ? "opacity-60" : ""}`} role="group" aria-label={`${data.month_name} ${toFa(String(year))}`}>
            {WEEKDAYS.map((w, i) => <span key={w} aria-hidden className={`pb-1 text-center text-xs font-bold ${i === 6 ? "text-rose-deep" : "text-ink-soft"}`}>{w}</span>)}
            {Array.from({ length: data.leading_blanks }, (_, i) => <span key={`b${i}`} aria-hidden />)}
            {data.days.map((d) => {
              const isToday = d.date === today;
              const marks = marksOf(d);
              return (
                <button key={d.date} data-testid={`day-${d.day}`} onClick={() => setOpen(d)} aria-label={dayLabel(d, data.month_name)} aria-current={isToday ? "date" : undefined}
                  className={`${cell} ${isToday ? "bg-brand-tint ring-2 ring-brand-deep" : d.trips.length ? "bg-sunken" : ""} ${d.is_holiday ? "text-rose-deep" : "text-ink"}`}>
                  <span className="tabular-nums">{faNum(d.day)}</span>
                  <span className="flex h-1.5 items-center gap-[3px]" aria-hidden>
                    {marks.map((m) => <i key={m} className={`size-1.5 rounded-full ${MARKS.find((x) => x.id === m)!.dot}`} />)}
                  </span>
                  {d.trips.length > 0 && <i aria-hidden className="absolute inset-x-1.5 bottom-1 h-0.5 rounded-full bg-brand-deep" />}
                </button>
              );
            })}
          </div>
          <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line pt-3 text-xs text-ink-soft" aria-label="راهنما">
            {MARKS.map((m) => <li key={m.id} className="flex items-center gap-1.5"><i className={`size-2 rounded-full ${m.dot}`} /> {m.label}</li>)}
            <li className="flex items-center gap-1.5"><i className="h-0.5 w-3 rounded-full bg-brand-deep" /> سفر</li>
            <li className="flex items-center gap-1.5 text-rose-deep"><i className="size-2 rounded-full bg-rose-deep" /> تعطیل</li>
          </ul>
        </>
      )}

      {current && !adding && <DaySheet circleId={circleId} members={members} day={current} monthName={data!.month_name} onClose={() => setOpen(null)} onAdd={setAdding} />}
      {open && adding === "expense" && <ExpenseSheet circleId={circleId} members={members} day={open.date} open onClose={() => { setAdding(null); setOpen(null); }} />}
      {open && adding === "meal" && <PlanSheet circleId={circleId} days={[open.date]} day={open.date} onClose={() => { setAdding(null); setOpen(null); }} />}
    </section>
  );
}

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return <div className="grid gap-1.5"><h3 className="text-xs font-bold text-ink-soft">{title}</h3>{children}</div>;
}

function DaySheet({ circleId, members, day, monthName, onClose, onAdd }: { circleId: string; members: Member[]; day: CalendarDay; monthName: string; onClose: () => void; onAdd: (k: "expense" | "meal") => void }) {
  const role = members.find((m) => m.is_me)?.role;
  const canAdd = can(role, "member");
  const { add, remove } = useCalendarActions(circleId);
  const [writing, setWriting] = useState(false);
  const [title, setTitle] = useState("");
  const [note, setNote] = useState("");
  const [shown, setShown] = useState(false);

  function save(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return setShown(true);
    add.mutate({ on: day.date, title: title.trim(), note: note.trim() }, { onSuccess: () => { setTitle(""); setNote(""); setWriting(false); setShown(false); } });
  }

  return (
    <Sheet open onClose={onClose} title={`${day.weekday} ${faNum(day.day)} ${monthName}`}>
      <div className="grid gap-4">
        {(day.is_holiday || day.occasions.length > 0) && (
          <p className="flex flex-wrap gap-2">
            {day.is_holiday && <span className="rounded-lg bg-rose-tint px-2.5 py-1 text-xs font-bold text-rose-deep">تعطیل</span>}
            {day.occasions.map((o) => <span key={o} className="rounded-lg bg-brand-tint px-2.5 py-1 text-xs font-bold text-brand-deep">{o}</span>)}
          </p>
        )}
        {isEmpty(day) && <p className="rounded-xl bg-sunken p-4 text-center text-sm text-ink-soft" data-testid="day-empty">برای این روز چیزی ثبت نشده{canAdd ? "؛ از پایین اضافه کن." : "."}</p>}
        {day.expenses && <Block title="هزینه‌ها"><p className="text-sm font-semibold">{spendLine(day)}</p></Block>}
        {day.trips.length > 0 && <Block title="سفر">{day.trips.map((t) => <Link key={t.id} href={`/circles/${circleId}/trips/${t.id}`} className="inline-flex items-center gap-2 text-sm font-semibold text-brand-deep underline-offset-4 hover:underline"><Icon name="trip" size={16} /> {t.title}</Link>)}</Block>}
        {day.meals.length > 0 && <Block title="غذا">{day.meals.map((m) => <p key={m.id} className="text-sm"><b>{MEAL_LABEL[m.meal] ?? m.meal}:</b> {m.title}{m.cooked && <span className="text-mint"> · پخته شد</span>}</p>)}</Block>}
        {day.recurring.length > 0 && <Block title="قسط و تکرارشونده">{day.recurring.map((r) => <p key={r.id} className="text-sm">{r.description}</p>)}</Block>}
        {day.notes.length > 0 && (
          <Block title="یادداشت‌ها">
            <ul className="grid gap-2">
              {day.notes.map((n) => (
                <li key={n.id} className="flex items-start gap-2 rounded-xl bg-amber-tint p-3">
                  <div className="min-w-0 flex-1"><p className="text-sm font-bold">{n.title}</p>{n.note && <p className="mt-0.5 text-sm text-ink-soft">{n.note}</p>}</div>
                  {(n.mine || can(role, "admin")) && <button aria-label={`حذف ${n.title}`} onClick={() => remove.mutate(n.id)} disabled={remove.isPending} className="grid size-10 shrink-0 place-items-center rounded-full text-rose-deep hover:bg-white/70"><Icon name="trash" size={16} /></button>}
                </li>
              ))}
            </ul>
            {remove.error && <p role="alert" className="text-sm text-rose-deep">{remove.error.message}</p>}
          </Block>
        )}

        {canAdd && !writing && (
          <div className="grid gap-2 border-t border-line pt-4" role="group" aria-label="افزودن به این روز">
            <p className="text-xs font-bold text-ink-soft">اضافه کن</p>
            <div className="grid grid-cols-3 gap-2">
              <Button variant="surface" onClick={() => onAdd("expense")}><Icon name="bills" size={18} /> هزینه</Button>
              <Button variant="surface" onClick={() => setWriting(true)}><Icon name="edit" size={18} /> یادداشت</Button>
              <Button variant="surface" onClick={() => onAdd("meal")}><Icon name="pot" size={18} /> غذا</Button>
            </div>
          </div>
        )}
        {canAdd && writing && (
          <form noValidate onSubmit={save} className="grid gap-3 border-t border-line pt-4" aria-label="یادداشت جدید">
            <Field label="چه چیزی؟" placeholder="تولد مریم، قرار دکتر، آخرین مهلت…" value={title} maxLength={80} autoFocus onChange={(e) => setTitle(e.target.value)} error={shown && !title.trim() ? "عنوان را بنویس" : null} />
            <Field label="توضیح (اختیاری)" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
            {add.error && <p role="alert" className="text-sm text-rose-deep">{add.error.message}</p>}
            <div className="flex gap-2">
              <Button type="submit" loading={add.isPending} className="h-12 flex-1">ثبت یادداشت</Button>
              <Button type="button" variant="ghost" className="h-12" onClick={() => setWriting(false)}>انصراف</Button>
            </div>
          </form>
        )}
        {!canAdd && <p className="text-xs text-ink-soft">ناظرها فقط می‌توانند ببینند.</p>}
      </div>
    </Sheet>
  );
}
