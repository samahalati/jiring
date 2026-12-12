"use client";
import { useState } from "react";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { categoryOf, Icon } from "@/components/ui/Icon";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { type Member, useRecurring, useRemoveRecurring, useSetRecurringActive } from "@/lib/api/hooks";
import { jalali } from "@/lib/jalali";
import { formatToman } from "@/lib/money";
import { can } from "@/lib/rbac";
import { describeRhythm } from "@/lib/recurring";
import { RecurringSheet } from "./RecurringSheet";

export function RecurringView({ circleId, members }: { circleId: string; members: Member[] }) {
  const { data, isLoading, error, refetch } = useRecurring(circleId);
  const toggle = useSetRecurringActive(circleId);
  const remove = useRemoveRecurring(circleId);
  const [sheet, setSheet] = useState(false);
  const canAdd = can(members.find((m) => m.is_me)?.role, "member");
  const name = (id: string) => members.find((m) => m.id === id)?.display_name ?? "؟";

  if (isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (error) return <ErrorState message={error.message} onRetry={() => refetch()} />;

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-3">
      {canAdd && (
        <button onClick={() => setSheet(true)} className="surface flex h-12 items-center justify-center gap-2 rounded-full text-sm font-semibold transition active:scale-95">
          <Icon name="plus" size={18} /> هزینه‌ی تکرارشونده‌ی جدید
        </button>
      )}
      {!data?.length ? (
        <Empty title="هزینه‌ی تکرارشونده‌ای نیست" hint="اجاره، اینترنت یا قبض‌هایی که هر دوره تکرار می‌شوند را یک بار تعریف کن؛ خودش ثبت می‌شود." />
      ) : (
        <ul className="grid grid-cols-[minmax(0,1fr)] gap-2.5">
          {data.map((r) => (
            <li key={r.id} className="surface grid grid-cols-[minmax(0,1fr)] gap-2 rounded-3xl p-4" data-testid="recurring-item">
              <div className="flex items-center gap-3">
                <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-sunken text-ink"><Icon name={categoryOf(r.category ?? "bills").icon} /></span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-semibold">{r.description}{!r.active && <span className="ms-2 rounded-full bg-ink/10 px-2 py-0.5 align-middle text-[11px] font-bold text-ink-soft">متوقف</span>}</span>
                  <span className="block truncate text-xs text-ink-soft">{describeRhythm(r.unit ?? "month", r.every ?? 1, r.calendar ?? "jalali", r.anchor_day ?? 1)} · {name(r.paid_by)} پرداخت می‌کند</span>
                </span>
                <span className="font-bold tabular-nums">{formatToman(r.amount)}</span>
              </div>
              {r.active ? (
                <p className="text-xs text-ink-soft">نوبت‌های بعدی: {r.upcoming.map((d) => jalali(d)).join(" ، ")}</p>
              ) : (
                r.paused_reason && <p role="status" className="text-xs text-coral-deep">{r.paused_reason}</p>
              )}
              {canAdd && (
                <div className="flex items-center gap-1">
                  <button onClick={() => toggle.mutate({ recurring_id: r.id, active: !r.active })} className="mt-2 rounded-full px-3 py-1.5 text-xs font-semibold text-ink-soft transition hover:bg-sunken">
                    {r.active ? "توقف موقت" : "ادامه"}
                  </button>
                  <InlineConfirm icon={<Icon name="trash" size={14} />} label="حذف" confirmLabel="بله، حذف شود" onConfirm={() => remove.mutate(r.id)} />
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {sheet && <RecurringSheet circleId={circleId} members={members} open onClose={() => setSheet(false)} />}
    </div>
  );
}
