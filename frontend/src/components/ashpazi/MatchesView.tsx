"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon } from "@/components/ui/Icon";
import { type Match, useMatches } from "@/lib/api/hooks";
import { fmtQty, type Unit } from "@/lib/ashpazi";
import { faNum, formatToman } from "@/lib/money";

const TABS = [
  { id: "ready", label: "الان می‌پزم" },
  { id: "almost", label: "کم‌وکسری (تا ۲ قلم)" },
  { id: "all", label: "همه" },
] as const;
const STATUS = { ready: ["آماده‌ی پخت", "bg-mint/20 text-mint"], almost: ["کم‌وکسری", "bg-coral/20 text-coral-deep"], far: ["مواد کم است", "bg-ink/10 text-ink-soft"] } as const;

/** Ranked "what can I cook with this?" - exact missing amounts and what they would cost today. */
export function MatchesView({ circleId, scope, canEdit, onPlan }: { circleId: string; scope: "mine" | "circle"; canEdit: boolean; onPlan: (recipeId: string, servings: number) => void }) {
  const { data, isLoading, error, refetch } = useMatches(circleId, scope);
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("ready");
  if (isLoading) return <div className="grid place-items-center py-10"><Dots /></div>;
  if (error || !data) return <ErrorState message={error?.message ?? "خطا"} onRetry={() => refetch()} />;
  const shown = data.filter((m) => tab === "all" || m.status === tab);
  const counts = { ready: data.filter((m) => m.status === "ready").length, almost: data.filter((m) => m.status === "almost").length };
  return (
    <section className="grid gap-3" aria-label="چی می‌شود پخت">
      <div className="flex gap-2 overflow-x-auto pb-1" role="group" aria-label="فیلتر نتیجه">
        {TABS.map((t) => (
          <button key={t.id} aria-pressed={tab === t.id} onClick={() => setTab(t.id)} className="glass shrink-0 rounded-full px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:bg-ink aria-pressed:text-white">
            {t.label}{t.id !== "all" && <span className="ms-1.5 rounded-full bg-white/50 px-1.5 text-xs aria-pressed:bg-white/20">{faNum(counts[t.id])}</span>}
          </button>
        ))}
      </div>
      {!shown.length ? (
        <Empty title={tab === "ready" ? "با این مواد هنوز غذایی کامل نمی‌شود" : "غذایی پیدا نشد"} hint={tab === "ready" ? "چند ماده‌ی دیگر اضافه کن یا به «کم‌وکسری» نگاه کن." : undefined} />
      ) : (
        <ul className="grid gap-2.5">
          {shown.map((m) => <MatchCard key={m.recipe} m={m} canEdit={canEdit} onPlan={onPlan} />)}
        </ul>
      )}
    </section>
  );
}

function MatchCard({ m, canEdit, onPlan }: { m: Match; canEdit: boolean; onPlan: (id: string, servings: number) => void }) {
  const [label, tone] = STATUS[m.status as keyof typeof STATUS];
  return (
    <li className="glass grid gap-2 rounded-3xl p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0"><p className="truncate font-semibold">{m.title}</p><p className="text-xs text-ink-soft">{faNum(m.covered)} از {faNum(m.total)} ماده در خانه هست · {faNum(m.minutes)} دقیقه · {faNum(m.servings)} نفر</p></div>
        <span className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-bold ${tone}`}>{label}</span>
      </div>
      {m.uses_expiring.length > 0 && <p className="inline-flex items-center gap-1 text-xs font-semibold text-coral-deep"><Icon name="calendar" size={14} /> {m.uses_expiring.join("، ")} زودتر از بقیه تاریخ می‌گذرد؛ این غذا مصرفش می‌کند</p>}
      {m.missing.length > 0 && (
        <p className="text-xs text-ink-soft">کم داری: {m.missing.map((x) => `${x.name} (${fmtQty(x.qty, x.unit as Unit)})`).join("، ")} · حدود <b className="text-ink">{formatToman(m.missing_cost)}</b></p>
      )}
      {canEdit && <Button size="sm" variant="glass" className="justify-self-start" onClick={() => onPlan(m.recipe, m.servings)}><Icon name="calendar" size={16} /> {m.missing.length ? "به برنامه و لیست خرید اضافه کن" : "به برنامه اضافه کن"}</Button>}
    </li>
  );
}
