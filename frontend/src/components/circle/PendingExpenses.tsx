"use client";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { Icon } from "@/components/ui/Icon";
import { useMe, type ExpenseIn } from "@/lib/api/hooks";
import { outbox, usePending } from "@/lib/offline";
import { formatToman } from "@/lib/money";

/** Expenses saved on this device but not on the server yet. They don't touch balances until they sync. */
export function PendingExpenses({ circleId }: { circleId: string }) {
  const items = usePending(useMe().data?.id, circleId);
  if (!items.length) return null;
  return (
    <ul className="grid gap-2.5" aria-label="هزینه‌های در صف همگام‌سازی">
      {items.map((i) => {
        const b = i.body as ExpenseIn;
        return (
          <li key={i.id} data-testid="pending-expense" className="glass grid gap-1 rounded-3xl border-dashed p-4">
            <div className="flex items-center gap-3">
              <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-ink/10 text-ink-soft"><Icon name="download" size={20} className="rotate-180" /></span>
              <span className="min-w-0 flex-1">
                <span className="block truncate font-semibold">{b.description}</span>
                <span className={`block text-xs ${i.error ? "text-coral-deep" : "text-ink-soft"}`}>{i.error ?? "منتظر اتصال؛ خودکار ثبت می‌شود"}</span>
              </span>
              <span className="font-bold tabular-nums">{formatToman(b.amount)}</span>
            </div>
            <InlineConfirm icon={<Icon name="trash" size={14} />} label={i.error ? "حذف" : "لغو"} confirmLabel="بله، حذف شود" onConfirm={() => outbox.discard(i.id)} />
          </li>
        );
      })}
    </ul>
  );
}
