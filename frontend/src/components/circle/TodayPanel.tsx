"use client";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { ErrorState } from "@/components/ui/ErrorState";
import { categoryOf, Icon, type IconName } from "@/components/ui/Icon";
import { InstallCard } from "@/components/pwa/InstallCard";
import { type Member, usePlanActions, useToday, useWeather } from "@/lib/api/hooks";
import { budgetLine } from "@/lib/budgets";
import { toFa } from "@/lib/digits";
import { jalali } from "@/lib/jalali";
import { faNum, formatToman } from "@/lib/money";
import { can } from "@/lib/rbac";
import { aqiBand, balanceLine, dayWord, MEAL_LABEL, nextPrayer, PRAYER_LABEL, weatherLabel } from "@/lib/today";
import type { PrayerKey } from "@/lib/today";

const TONE = { good: "bg-mint/15 text-mint", warn: "bg-amber-200/70 text-amber-900", bad: "bg-coral/20 text-coral-deep" } as const;

function Card({ icon, title, children, action }: { icon: IconName; title: string; children: React.ReactNode; action?: { label: string; onClick: () => void } }) {
  return (
    <section className="glass grid gap-2.5 rounded-3xl p-4" aria-label={title}>
      <div className="flex items-center gap-3">
        <span className="grid size-10 place-items-center rounded-2xl bg-ink text-coral"><Icon name={icon} size={20} /></span>
        <h2 className="display flex-1 text-lg font-bold">{title}</h2>
        {action && <button onClick={action.onClick} className="rounded-full px-3 py-1.5 text-xs font-semibold text-ink-soft transition hover:bg-white/60">{action.label}</button>}
      </div>
      {children}
    </section>
  );
}

function Prayer({ times }: { times: Record<PrayerKey, string> & { method: string } }) {
  const now = new Date();
  const next = nextPrayer(times, now.getHours() * 60 + now.getMinutes());
  return (
    <section className="glass grid gap-2.5 rounded-3xl p-4" aria-label="اوقات شرعی">
      <h2 className="display text-lg font-bold">اوقات شرعی</h2>
      <ul className="grid grid-cols-3 gap-2">
        {PRAYER_LABEL.map(([k, label]) => (
          <li key={k} aria-current={k === next ? "time" : undefined} className={`grid gap-0.5 rounded-2xl px-2 py-2 text-center ${k === next ? "bg-ink text-white" : "bg-white/50"}`}>
            <span className="text-[11px] opacity-80">{label}</span>
            <span className="font-bold tabular-nums">{toFa(times[k])}</span>
          </li>
        ))}
      </ul>
      <p className="text-xs text-ink-soft">{times.method}؛ تا چند دقیقه با جدول رسمی تفاوت دارد.</p>
    </section>
  );
}

function Weather() {
  const { data } = useWeather();
  const w = data?.weather;
  if (!w) return null; // provider off or down: the day card simply has no weather line
  const band = w.aqi != null ? aqiBand(w.aqi) : null;
  return (
    <p className="flex flex-wrap items-center gap-2 text-sm">
      <span className="font-semibold">{faNum(Math.round(w.temp))}° {weatherLabel(w.code)}</span>
      {w.low != null && w.high != null && <span className="text-ink-soft">{faNum(Math.round(w.low))}° تا {faNum(Math.round(w.high))}°</span>}
      {band && <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${TONE[band.tone]}`}>{band.label} · {faNum(w.aqi ?? 0)}</span>}
    </p>
  );
}

/** "Open the app in the morning": the date, and only what needs the circle's attention today. */
export function TodayPanel({ circleId, members, onGo }: { circleId: string; members: Member[]; onGo: (tab: string) => void }) {
  const { data: t, isLoading, error, refetch } = useToday(circleId);
  const { put: plan } = usePlanActions(circleId);
  const canPlan = can(members.find((m) => m.is_me)?.role, "member");
  if (isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (!t) return <ErrorState message={error?.message ?? "خطا"} onRetry={() => refetch()} />;

  const { money, cook, trip } = t;
  const nothingMoney = money.balance === 0 && !money.to_confirm && !money.recurring_due.length && !money.budgets.length;
  return (
    <div className="grid gap-3">
      <InstallCard />
      <section className="glass grid gap-2 rounded-3xl p-5" aria-label="امروز">
        <p className="text-sm text-ink-soft">{t.weekday}</p>
        <h2 className="display text-3xl font-extrabold">{faNum(t.jalali.day)} {t.jalali.month_name} {faNum(t.jalali.year).replace(/٬/g, "")}</h2>
        <div className="flex flex-wrap gap-2">
          {t.occasions.map((o) => <span key={o} className="rounded-full bg-coral/20 px-3 py-1 text-xs font-bold text-coral-deep">{o}</span>)}
          {t.is_holiday && <span className="rounded-full bg-ink px-3 py-1 text-xs font-bold text-white">تعطیل</span>}
          {t.lunar.map((l) => <span key={l.name} title="بر پایه‌ی تقویم حسابی؛ ممکن است ۱ تا ۲ روز با اعلام رسمی فرق کند" className="rounded-full border border-dashed border-coral-deep/60 px-3 py-1 text-xs font-bold text-coral-deep">{l.name} <span className="font-normal">(تقریبی{l.likely_holiday ? "، احتمالاً تعطیل" : ""})</span></span>)}
        </div>
        <Weather />
      </section>

      <Prayer times={t.prayer} />

      <Card icon="wallet" title="حساب‌وکتاب" action={{ label: "تسویه", onClick: () => onGo("balances") }}>
        <p className="font-semibold">{balanceLine(money.balance)}</p>
        {money.to_confirm > 0 && <button onClick={() => onGo("balances")} className="rounded-2xl bg-coral/20 px-3 py-2 text-start text-sm font-semibold text-coral-deep">{faNum(money.to_confirm)} پرداخت منتظر تأیید توست</button>}
        {money.recurring_due.map((r) => (
          <p key={r.id} className="flex justify-between text-sm"><span>{r.description} · {jalali(r.next_due)}</span><span className="tabular-nums">{formatToman(r.amount)}</span></p>
        ))}
        {money.budgets.map((b) => (
          <button key={b.category} onClick={() => onGo("summary")} data-testid={`today-budget-${b.category}`} className="rounded-2xl bg-coral/20 px-3 py-2 text-start text-sm font-semibold text-coral-deep">
            بودجه‌ی {categoryOf(b.category).label} {b.state === "over" ? "تمام شد" : "رو به پایان است"} · {budgetLine(b)}
          </button>
        ))}
        {nothingMoney && <p className="text-sm text-ink-soft">کاری برای امروز نیست.</p>}
      </Card>

      <Card icon="pot" title="امروز چی بپزیم؟" action={{ label: "آشپزی", onClick: () => onGo("cook") }}>
        {cook.meals.map((m) => <p key={m.meal} className="text-sm"><b>{MEAL_LABEL[m.meal] ?? m.meal}:</b> {m.title} <span className="text-ink-soft">({faNum(m.servings)} نفر)</span></p>)}
        {cook.suggestion ? (
            <div className="grid gap-2 rounded-2xl bg-white/50 p-3" data-testid="dinner-suggestion">
              <p className="text-sm text-ink-soft">پیشنهاد امشب از روی مواد خانه</p>
              <p className="font-semibold">{cook.suggestion.title} <span className="text-sm font-normal text-ink-soft">({faNum(cook.suggestion.servings)} نفر)</span></p>
              <p className="text-xs text-ink-soft">
                {cook.suggestion.missing.length ? `کم داری: ${cook.suggestion.missing.join("، ")} (حدود ${formatToman(cook.suggestion.missing_cost)})` : "همه‌ی موادش را داری"}
                {cook.suggestion.uses_expiring.length > 0 && ` · از ${cook.suggestion.uses_expiring.join("، ")} که زود تاریخ‌مصرفش تمام می‌شود استفاده می‌کند`}
              </p>
              {canPlan && (
                <Button size="sm" loading={plan.isPending} onClick={() => plan.mutate({ day: t.date, meal: "dinner", recipe: cook.suggestion!.recipe, servings: cook.suggestion!.servings })}>
                  امشب همین را می‌پزیم
                </Button>
              )}
              {plan.error && <p role="alert" className="text-xs text-coral-deep">{plan.error.message}</p>}
            </div>
          ) : !cook.meals.length && <button onClick={() => onGo("cook")} className="text-start text-sm text-ink-soft underline-offset-4 hover:underline">چیزی برنامه‌ریزی نشده؛ ببین با مواد خانه چه می‌شود پخت</button>}
        {cook.expiring.map((e) => (
          <p key={e.name} className="text-sm text-coral-deep">{e.name} {e.days_left === 0 ? "امروز" : `${dayWord(e.days_left)}`} تاریخ‌مصرفش تمام می‌شود{e.mine ? "" : " (مال دیگری)"}</p>
        ))}
      </Card>

      {trip && (
        <Card icon="trip" title={trip.kind === "active" ? "در سفر" : "سفر بعدی"} action={{ label: "باز کردن", onClick: () => onGo("trips") }}>
          <p className="font-semibold">{trip.title}</p>
          {trip.kind === "active" ? (
            <>
              <p className="text-sm text-ink-soft">روز {faNum(trip.day_number ?? 1)} از {faNum(trip.days_total ?? 1)}</p>
              {trip.items.map((i, k) => <p key={k} className="text-sm">{i.time ? `${faNum(Number(i.time.slice(0, 2)))}:${i.time.slice(3, 5).replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[+d]!)} · ` : ""}{i.title}{i.place ? ` (${i.place})` : ""}</p>)}
              {!trip.items.length && <p className="text-sm text-ink-soft">برنامه‌ای برای امروز ثبت نشده.</p>}
            </>
          ) : <p className="text-sm text-ink-soft">{dayWord(trip.days_to_go ?? 0)} شروع می‌شود</p>}
        </Card>
      )}
      <p className="px-2 text-center text-xs text-ink-soft">{t.calendar_note}</p>
    </div>
  );
}
