"use client";
import { useState } from "react";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { CATEGORIES, categoryOf, Icon } from "@/components/ui/Icon";
import { type Member, useChangeExpense, useExpenses, useMe } from "@/lib/api/hooks";
import { jalali } from "@/lib/jalali";
import { formatToman } from "@/lib/money";
import { usePending } from "@/lib/offline";
import { can } from "@/lib/rbac";
import { EditExpenseSheet } from "./EditExpenseSheet";
import { PendingExpenses } from "./PendingExpenses";
import { RecurringView } from "./RecurringView";

export function ExpensesPanel({ circleId, members, tag }: { circleId: string; members: Member[]; tag?: string }) {
  const [category, setCategory] = useState<string>();
  const [q, setQ] = useState("");
  const [view, setView] = useState<"list" | "recurring">("list");
  const { data, isLoading, error, refetch, hasNextPage, fetchNextPage, isFetchingNextPage } = useExpenses(circleId, { category, q: q || undefined, tag });
  const { remove } = useChangeExpense(circleId);
  const meId = useMe().data?.id;
  const waiting = new Map(usePending(meId, circleId).filter((i) => i.target && !i.error).map((i) => [i.target, i.kind]));
  const myMember = members.find((m) => m.is_me); // created_by is a membership id
  const isAdmin = can(myMember?.role, "admin");
  const [editing, setEditing] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const name = (id: string) => members.find((m) => m.id === id)?.display_name ?? "؟";

  return (
    <section className="grid gap-4">
      {!tag && (
        <div role="tablist" aria-label="نمای هزینه‌ها" className="grid grid-cols-2 gap-1 rounded-full bg-sunken p-1">
          {([["list", "هزینه‌ها"], ["recurring", "تکرارشونده"]] as const).map(([id, label]) => (
            <button key={id} role="tab" aria-selected={view === id} onClick={() => setView(id)} className="h-9 rounded-full text-sm font-semibold transition aria-selected:bg-ink aria-selected:text-white">{label}</button>
          ))}
        </div>
      )}
      {view === "recurring" && !tag ? <RecurringView circleId={circleId} members={members} /> : (<>
      <div className="flex flex-wrap items-center gap-2">
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="جستجو در هزینه‌ها" aria-label="جستجو" className="surface h-11 min-w-0 flex-1 rounded-xl px-4 outline-none placeholder:text-ink-soft/60 focus:border-ink focus:ring-4 focus:ring-ink/10" />
        <a href={`/api/v1/circles/${circleId}/expenses/export.csv`} className="surface grid h-11 place-items-center rounded-xl px-4 text-sm font-semibold hover:bg-sunken" aria-label="دریافت فایل CSV"><Icon name="download" size={18} /></a>
      </div>
      <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1" role="group" aria-label="فیلتر دسته‌بندی">
        {[{ id: undefined, label: "همه", icon: "coins" as const }, ...CATEGORIES].map((c) => (
          <button key={c.id ?? "all"} aria-pressed={category === c.id} onClick={() => setCategory(c.id)}
            className="surface flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:bg-ink aria-pressed:text-white">
            <Icon name={c.icon} size={16} /> {c.label}
          </button>
        ))}
      </div>

      {!tag && <PendingExpenses circleId={circleId} />}
      {isLoading ? (
        <div className="grid place-items-center py-12"><Dots /></div>
      ) : error && !data ? (
        <ErrorState message={error.message} onRetry={() => refetch()} />
      ) : !data?.expenses.length ? (
        <Empty title="هزینه‌ای ثبت نشده" hint="با دکمه‌ی + اولین هزینه را اضافه کن." />
      ) : (
        <ul className="surface divide-y divide-line overflow-hidden rounded-2xl">
          {data.expenses.map((e) => {
            const cat = categoryOf(e.category ?? "other");
            const expanded = open === e.id;
            return (
              <li key={e.id}>
                <button className="flex w-full items-center gap-3 px-4 py-3.5 text-start transition hover:bg-canvas" aria-expanded={expanded} onClick={() => setOpen(expanded ? null : e.id)}>
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-sunken text-ink"><Icon name={cat.icon} size={20} /></span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-semibold">{waiting.get(e.id) === "void" && <s className="opacity-60">{e.description}</s>}{waiting.get(e.id) !== "void" && e.description}{waiting.has(e.id) && <span data-testid="row-waiting" className="ms-2 rounded-full bg-ink px-2 py-0.5 align-middle text-[11px] font-bold text-white">{waiting.get(e.id) === "void" ? "حذف در صف" : "ویرایش در صف"}</span>}{e.tag?.startsWith("trip:") && <span className="ms-2 rounded-full bg-coral-tint px-2 py-0.5 align-middle text-[11px] font-bold text-coral-deep">سفر</span>}</span>
                    <span className="block truncate text-xs text-ink-soft">{e.payers.map((p) => name(p.member)).join("، ")} پرداخت کرد · {jalali(e.spent_on ?? e.created_at)}</span>
                  </span>
                  <span className="font-bold tabular-nums">{formatToman(e.amount)}</span>
                </button>
                {expanded && (
                  <div className="animate-rise grid gap-1 border-t border-line px-4 pb-4 pt-3 text-sm">
                    {e.shares.map((s) => (
                      <p key={s.member} className="flex justify-between"><span>{name(s.member)}</span><span className="tabular-nums">{formatToman(s.amount)}</span></p>
                    ))}
                    {e.note && <p className="mt-1 text-xs text-ink-soft">{e.note}</p>}
                    {!waiting.has(e.id) && (isAdmin || e.created_by === myMember?.id) && (
                      <div className="flex flex-wrap gap-1">
                        <button onClick={() => setEditing(e.id)} className="mt-2 inline-flex items-center gap-1.5 self-start rounded-full px-3 py-1.5 text-xs font-semibold text-ink-soft transition hover:bg-sunken"><Icon name="edit" size={14} /> ویرایش</button>
                        <InlineConfirm icon={<Icon name="trash" size={14} />} label="باطل کردن" confirmLabel="بله، باطل شود" onConfirm={() => remove.mutate({ expense: e.id })} />
                      </div>
                    )}
                    {remove.error && <p role="alert" className="text-xs text-coral-deep">{remove.error.message}</p>}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {editing && data?.expenses.find((x) => x.id === editing) && <EditExpenseSheet circleId={circleId} expense={data.expenses.find((x) => x.id === editing)!} onClose={() => setEditing(null)} />}
      {hasNextPage && (
        <button onClick={() => fetchNextPage()} disabled={isFetchingNextPage} className="surface mx-auto flex h-11 items-center gap-2 rounded-full px-6 text-sm font-semibold transition active:scale-95">
          {isFetchingNextPage ? <Dots /> : "نمایش بیشتر"}
        </button>
      )}
      </>)}
    </section>
  );
}
