"use client";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon } from "@/components/ui/Icon";
import { type Member, useTrips } from "@/lib/api/hooks";
import { daysUntil, inclusiveDays, nowruzIso, upcomingNowruzYear } from "@/lib/jdate";
import { jalaliShort } from "@/lib/jalali";
import { faNum, formatToman } from "@/lib/money";
import { can } from "@/lib/rbac";
import { find, TRIP_KINDS } from "./meta";
import { TripSheet } from "./TripSheet";

export const countdown = (start: string, end: string): { text: string; tone: "soon" | "now" | "past" } => {
  const d = daysUntil(start);
  if (daysUntil(end) < 0) return { text: "تمام شد", tone: "past" };
  if (d <= 0) return { text: "در جریان", tone: "now" };
  return { text: d === 1 ? "فردا" : `${faNum(d)} روز مانده`, tone: "soon" };
};

export function TripsPanel({ circleId, members }: { circleId: string; members: Member[] }) {
  const { data, isLoading, error, refetch } = useTrips(circleId);
  const [sheet, setSheet] = useState<null | "plain" | "nowruz">(null);
  const canEdit = can(members.find((m) => m.is_me)?.role, "member");
  const left = daysUntil(nowruzIso(upcomingNowruzYear()));
  const nowruzSoon = left > 0 && left <= 60; // only a gentle suggestion: trips are for any time of year

  return (
    <section className="grid gap-4">
      {canEdit && (
        <div className="glass relative overflow-hidden rounded-3xl p-5">
          <div className="pointer-events-none absolute -end-6 -top-6 size-28 rounded-full bg-coral/30 blur-2xl" />
          <p className="text-sm text-ink-soft">هر وقت، هر جا</p>
          <p className="display mb-3 text-2xl font-extrabold">سفر بعدی‌تان را برنامه‌ریزی کنید</p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => setSheet("plain")}><Icon name="plus" size={16} /> سفر جدید</Button>
            {nowruzSoon && <Button size="sm" variant="glass" onClick={() => setSheet("nowruz")}><Icon name="calendar" size={16} /> برنامه‌ی نوروز ({faNum(left)} روز مانده)</Button>}
          </div>
        </div>
      )}

      {isLoading ? (
        <div className="grid place-items-center py-12"><Dots /></div>
      ) : error && !data ? (
        <ErrorState message={error.message} onRetry={() => refetch()} />
      ) : !data?.length ? (
        <Empty title="هنوز سفری ثبت نشده" hint={canEdit ? "اولین سفر را بساز؛ وسایل و بودجه خودکار آماده می‌شود." : "مدیر حلقه هنوز سفری نساخته."} />
      ) : (
        <ul className="grid gap-3">
          {data.map((t, i) => {
            const c = countdown(t.start_date, t.end_date);
            const k = find(TRIP_KINDS, t.kind);
            return (
              <li key={t.id} className="animate-rise" style={{ animationDelay: `${Math.min(i, 6) * 50}ms` }}>
                <Link href={`/circles/${circleId}/trips/${t.id}`} className="glass flex items-center gap-4 rounded-3xl p-4 transition active:scale-[0.99]">
                  <span className="grid size-14 shrink-0 place-items-center rounded-2xl bg-ink text-coral"><Icon name={k.icon} size={26} /></span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-lg font-bold">{t.title}</span>
                    <span className="block truncate text-xs text-ink-soft">{t.destination || k.label} · {jalaliShort(t.start_date)} تا {jalaliShort(t.end_date)} · {faNum(inclusiveDays(t.start_date, t.end_date))} روز</span>
                    {t.budget != null && <span className="block text-xs text-ink-soft">بودجه: {formatToman(t.budget)}</span>}
                  </span>
                  <span className={`shrink-0 rounded-full px-3 py-1 text-xs font-bold ${c.tone === "now" ? "bg-mint/20 text-mint" : c.tone === "past" ? "bg-ink/10 text-ink-soft" : "bg-coral/20 text-coral-deep"}`}>{c.text}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
      {sheet && <TripSheet circleId={circleId} open nowruz={sheet === "nowruz"} onClose={() => setSheet(null)} />}
    </section>
  );
}
