"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { type Recipe, useBuyGroceries, useMealPlan, usePlanActions, useShopping } from "@/lib/api/hooks";
import { fmtQty, type Unit } from "@/lib/ashpazi";
import { jalaliShort } from "@/lib/jalali";
import { addDays, eachDay, todayIso } from "@/lib/jdate";
import { faNum, formatToman, parseToman, toRial } from "@/lib/money";
import { MEALS, PlanSheet } from "./PlanSheet";

function Shopping({ circleId, start, end, canEdit }: { circleId: string; start: string; end: string; canEdit: boolean }) {
  const { data, isLoading, error, refetch } = useShopping(circleId, start, end);
  const buy = useBuyGroceries(circleId);
  const [actual, setActual] = useState("");
  if (isLoading) return <div className="grid place-items-center py-8"><Dots /></div>;
  if (error || !data) return <ErrorState message={error?.message ?? "خطا"} onRetry={() => refetch()} />;
  if (!data.rows.length) return null;
  return (
    <section className="glass grid gap-3 rounded-3xl p-4" aria-label="لیست خرید">
      <div className="flex items-end justify-between"><h3 className="display text-lg font-extrabold">لیست خرید این هفته</h3><p className="font-bold">{formatToman(data.total)}</p></div>
      <ul className="grid gap-1.5 text-sm">
        {data.rows.map((r) => (
          <li key={r.ingredient} className="flex justify-between gap-3"><span>{r.name} <span className="text-ink-soft">· {fmtQty(r.qty, r.unit as Unit)}</span></span><span className="tabular-nums">{r.price == null ? "—" : formatToman(r.cost)}</span></li>
        ))}
      </ul>
      {data.missing.length > 0 && <p role="note" className="text-xs text-coral-deep">قیمت {data.missing.join("، ")} ثبت نشده؛ جمع بالا کمتر از واقعیت است.</p>}
      {data.purchase ? (
        <p className="inline-flex items-center gap-1 justify-self-start rounded-full bg-mint/20 px-3 py-1 text-xs font-bold text-mint"><Icon name="check" size={14} /> {formatToman(data.purchase.amount)} در دفتر خرج‌ها ثبت شد</p>
      ) : canEdit && (
        <div className="grid gap-2 border-t border-white/60 pt-3">
          <Field label="مبلغ واقعی فاکتور (تومان، اختیاری)" inputMode="numeric" value={actual ? faNum(parseToman(actual)) : ""} onChange={(e) => setActual(String(parseToman(e.target.value) || ""))} hint="خالی بگذاری، جمع تخمینی ثبت می‌شود و بین همه‌ی اعضا تقسیم می‌شود." />
          <Button loading={buy.isPending} onClick={() => buy.mutate({ start, end, amount: actual ? toRial(parseToman(actual)) : null })}><Icon name="coins" size={16} /> خرید انجام شد؛ تقسیم کن</Button>
          {buy.error && <p role="alert" className="text-sm text-coral-deep">{buy.error.message}</p>}
        </div>
      )}
    </section>
  );
}

const shortDate = (iso: string) => jalaliShort(iso);

export function PlanView({ circleId, canEdit }: { circleId: string; canEdit: boolean }) {
  const start = todayIso();
  const end = addDays(start, 6);
  const days = eachDay(start, end);
  const { data, isLoading, error, refetch } = useMealPlan(circleId, start, end);
  const { remove } = usePlanActions(circleId);
  const [slot, setSlot] = useState<null | { day?: string; meal?: "lunch" | "dinner"; recipe?: Recipe; servings?: number }>(null);
  if (isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (error) return <ErrorState message={error.message} onRetry={() => refetch()} />;
  const entry = (day: string, meal: string) => data?.find((e) => e.day === day && e.meal === meal);
  const week = (data ?? []).reduce((s, e) => s + e.total, 0);
  return (
    <div className="grid gap-4">
      {!data?.length && <Empty title="هفته‌ی بعد چی بپزیم؟" hint={canEdit ? "غذاها را در برنامه بچین؛ لیست خرید و هزینه خودکار ساخته می‌شود." : undefined} />}
      {days.map((day, i) => (
        <article key={day} className="glass grid gap-2 rounded-3xl p-3.5">
          <h3 className="display text-base font-extrabold">{["امروز", "فردا"][i] ?? shortDate(day)}{i < 2 && <span className="text-xs font-medium text-ink-soft"> · {shortDate(day)}</span>}</h3>
          {MEALS.map((m) => {
            const e = entry(day, m.id);
            return (
              <div key={m.id} className="flex items-center gap-2 text-sm">
                <span className="w-12 shrink-0 text-xs text-ink-soft">{m.label}</span>
                {e ? (
                  <>
                    <span className="min-w-0 flex-1 truncate font-semibold">{e.title} <span className="font-normal text-ink-soft">· {faNum(e.servings)} نفر · {formatToman(e.total)}</span></span>
                    {canEdit && <button aria-label={`حذف ${e.title}`} onClick={() => remove.mutate(e.id)} className="grid size-9 place-items-center rounded-full text-coral-deep"><Icon name="trash" size={16} /></button>}
                  </>
                ) : canEdit ? (
                  <button onClick={() => setSlot({ day, meal: m.id })} className="inline-flex h-9 items-center gap-1 rounded-full border border-dashed border-ink/25 px-3 text-xs font-semibold text-ink-soft"><Icon name="plus" size={14} /> افزودن {m.label}</button>
                ) : <span className="text-ink-soft">—</span>}
              </div>
            );
          })}
        </article>
      ))}
      {week > 0 && <p className="text-center text-sm text-ink-soft">هزینه‌ی غذای هفته: <b className="text-ink">{formatToman(week)}</b></p>}
      <Shopping circleId={circleId} start={start} end={end} canEdit={canEdit} />
      {slot && <PlanSheet circleId={circleId} days={days} onClose={() => setSlot(null)} {...slot} />}
    </div>
  );
}
