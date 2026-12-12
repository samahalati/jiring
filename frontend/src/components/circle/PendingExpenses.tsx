"use client";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { Icon } from "@/components/ui/Icon";
import { type ExpenseIn, useMe } from "@/lib/api/hooks";
import { formatToman } from "@/lib/money";
import { outbox, retargetConflict, usePending } from "@/lib/offline";
import type { QueuedItem } from "@/lib/outbox";

const TITLE = { add: "هزینه‌ی جدید", edit: "ویرایش هزینه", void: "حذف هزینه" } as const;

function Actions({ item }: { item: QueuedItem }) {
  const current = item.conflict?.current;
  const kind = item.kind ?? "add";
  const discard = (label: string) => <InlineConfirm icon={<Icon name="trash" size={14} />} label={label} confirmLabel="بله، کنار گذاشته شود" onConfirm={() => outbox.discard(item.id)} />;
  if (!item.conflict) return discard(item.error ? "حذف" : "لغو");
  return (
    <div className="flex flex-wrap items-center gap-1">
      {current && (
        <button onClick={() => retargetConflict(item, current)} className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-ink px-3 py-1.5 text-xs font-semibold text-white transition active:scale-95">
          <Icon name="swap" size={14} /> {kind === "edit" ? "تغییر من روی نسخه‌ی جدید اعمال شود" : "نسخه‌ی جدید هم حذف شود"}
        </button>
      )}
      {discard(kind === "edit" ? "تغییر من کنار گذاشته شود" : "حذف من لازم نیست")}
    </div>
  );
}

/** Changes saved on this device but not on the server yet, and the ones the server refused (kept
 * visible with the reason). Balances only move when something actually syncs. */
export function PendingExpenses({ circleId }: { circleId: string }) {
  // Pending edits/deletes without a problem are shown as a badge on the expense row instead.
  const items = usePending(useMe().data?.id, circleId).filter((i) => (i.kind ?? "add") === "add" || i.error);
  if (!items.length) return null;
  return (
    <ul className="grid gap-2.5" aria-label="تغییرهای در صف همگام‌سازی">
      {items.map((i) => {
        const kind = i.kind ?? "add";
        const b = i.body as Partial<ExpenseIn>;
        return (
          <li key={i.id} data-testid={i.conflict ? "conflict-item" : "pending-expense"} className="surface grid gap-1 rounded-3xl border-dashed p-4">
            <div className="flex items-center gap-3">
              <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-ink/10 text-ink-soft"><Icon name={i.conflict ? "swap" : "download"} size={20} className={i.conflict ? "" : "rotate-180"} /></span>
              <span className="min-w-0 flex-1">
                <span className="block truncate font-semibold">{TITLE[kind]}{b.description ? `: ${b.description}` : ""}</span>
                <span className={`block text-xs ${i.error ? "text-coral-deep" : "text-ink-soft"}`}>{i.error ?? "منتظر اتصال؛ خودکار ثبت می‌شود"}</span>
              </span>
              {b.amount != null && <span className="font-bold tabular-nums">{formatToman(b.amount)}</span>}
            </div>
            <Actions item={i} />
          </li>
        );
      })}
    </ul>
  );
}
