"use client";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { categoryOf, Icon } from "@/components/ui/Icon";
import { type Member, useSummary } from "@/lib/api/hooks";
import { formatToman, faNum } from "@/lib/money";
import { can } from "@/lib/rbac";
import { BudgetCard } from "./BudgetCard";

export function SummaryPanel({ circleId, members }: { circleId: string; members: Member[] }) {
  const { data, isLoading, error, refetch } = useSummary(circleId);
  const name = (id: string) => members.find((m) => m.id === id)?.display_name ?? "؟";
  if (isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (error) return <ErrorState message={error.message} onRetry={() => refetch()} />;
  const budgets = <BudgetCard circleId={circleId} canManage={can(members.find((m) => m.is_me)?.role, "admin")} />;
  if (!data || data.count === 0) return <section className="grid gap-6">{budgets}<Empty title="هنوز آماری نیست" hint="بعد از ثبت چند هزینه اینجا نمودار می‌بینی." /></section>;
  const paid = Object.fromEntries(data.by_member_paid.map((r) => [r.member, r.total]));
  return (
    <section className="grid gap-6">
      {budgets}
      <div className="surface animate-pop rounded-3xl p-6 text-center">
        <p className="text-sm text-ink-soft">مجموع هزینه‌ها · {faNum(data.count)} مورد</p>
        <p className="display text-3xl [overflow-wrap:anywhere] sm:text-4xl">{formatToman(data.total)}</p>
      </div>
      <div className="surface grid gap-3 rounded-3xl p-5">
        <h2 className="display text-lg">به تفکیک دسته</h2>
        {data.by_category.map((c) => {
          const cat = categoryOf(c.category);
          const pct = Math.round((c.total / data.total) * 100);
          return (
            <div key={c.category} className="grid gap-1">
              <p className="flex items-center gap-2 text-sm"><Icon name={cat.icon} size={16} /> {cat.label}<span className="ms-auto tabular-nums">{formatToman(c.total)} · {faNum(pct)}٪</span></p>
              <div className="h-2.5 overflow-hidden rounded-full bg-sunken"><div className="h-full rounded-full bg-brand transition-[width] duration-700 ease-[var(--ease-glide)]" style={{ width: `${pct}%` }} /></div>
            </div>
          );
        })}
      </div>
      <div className="surface grid gap-2 rounded-3xl p-5">
        <h2 className="display text-lg">سهم هر نفر</h2>
        {data.by_member_owed.map((r) => (
          <p key={r.member} className="flex justify-between text-sm"><span>{name(r.member)}</span><span className="tabular-nums">سهم {formatToman(r.total)} · پرداخت {formatToman(paid[r.member] ?? 0)}</span></p>
        ))}
      </div>
    </section>
  );
}
