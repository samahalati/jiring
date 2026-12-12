"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { JalaliDate } from "@/components/ui/JalaliDate";
import { Sheet } from "@/components/ui/Sheet";
import { type Trip, type TripIn, useCreateTrip, useNowruz, useUpdateTrip } from "@/lib/api/hooks";
import { daysBetween, inclusiveDays, nowruzIso, todayIso as today, upcomingNowruzYear } from "@/lib/jdate";
import { faNum, groupDigits, parseToman, toRial, toToman } from "@/lib/money";
import { chip, TRIP_KINDS, TRIP_STATUS } from "./meta";


/** Create a trip, or edit `trip` when given (same form, so the two can never drift apart). */
export function TripSheet({ circleId, open, onClose, nowruz, trip }: { circleId: string; open: boolean; onClose: () => void; nowruz?: boolean; trip?: Trip }) {
  const router = useRouter();
  const create = useCreateTrip(circleId);
  const update = useUpdateTrip(circleId, trip?.id ?? "");
  const year = upcomingNowruzYear();
  const [hints, setHints] = useState(Boolean(nowruz)); // optional Nowruz quick-pick, never the default
  const windows = useNowruz(hints && !trip ? year : undefined);
  const [title, setTitle] = useState(trip?.title ?? (nowruz ? "سفر نوروزی" : ""));
  const [destination, setDestination] = useState(trip?.destination ?? "");
  const [kind, setKind] = useState<string>(trip?.kind ?? "shomal");
  const [status, setStatus] = useState<string>(trip?.status ?? "planning");
  const [start, setStart] = useState(trip?.start_date ?? (nowruz ? nowruzIso(year) : today()));
  const [end, setEnd] = useState(trip?.end_date ?? (nowruz ? nowruzIso(year) : today()));
  const [budget, setBudget] = useState(trip?.budget ? groupDigits(toToman(trip.budget)) : "");
  const [shown, setShown] = useState(false);
  const problem = !title.trim() ? "اسم سفر را بنویس" : daysBetween(start, end) < 0 ? "پایان سفر نباید قبل از شروعش باشد" : null;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (problem) return setShown(true);
    const body: TripIn = { title, destination, kind: kind as TripIn["kind"], start_date: start, end_date: end, budget: budget ? toRial(parseToman(budget)) : null, with_packing: true };
    if (trip) return update.mutate({ ...body, status: status as Trip["status"] }, { onSuccess: onClose });
    create.mutate(body, { onSuccess: (t) => { onClose(); router.push(`/circles/${circleId}/trips/${t.id}`); } });
  }
  const busy = create.isPending || update.isPending;
  const failure = create.error ?? update.error;

  return (
    <Sheet open={open} onClose={onClose} title={trip ? "ویرایش سفر" : "سفر جدید"}>
      <form onSubmit={submit} className="grid gap-5" noValidate>
        <Field label="اسم سفر" placeholder="مثلاً عید در شمال" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={80} autoFocus />
        <Field label="مقصد" placeholder="رامسر، یزد، کلاردشت…" value={destination} onChange={(e) => setDestination(e.target.value)} maxLength={80} />
        <fieldset>
          <legend className="mb-2 text-sm font-medium text-ink-soft">چه جور سفری؟ <span className="text-xs">(لیست وسایل پیشنهادی بر همین اساس ساخته می‌شود)</span></legend>
          <div className="flex flex-wrap gap-2">
            {TRIP_KINDS.map((k) => <button type="button" key={k.id} aria-pressed={kind === k.id} onClick={() => setKind(k.id)} className={chip}><Icon name={k.icon} size={16} /> {k.label}</button>)}
          </div>
        </fieldset>

        {!trip && (
          <div className="grid gap-2">
            <button type="button" aria-pressed={hints} onClick={() => setHints(!hints)} className={`${chip} justify-self-start`}><Icon name="calendar" size={16} /> بازه‌های آماده‌ی تعطیلات نوروز</button>
            {hints && windows.data && (
              <div className="flex flex-wrap gap-2" role="group" aria-label={`بازه‌ی پیشنهادی نوروز ${faNum(year).replace(/٬/g, "")}`}>
                {windows.data.windows.map((w) => (
                  <button type="button" key={w.key} aria-pressed={start === w.start && end === w.end} onClick={() => { setStart(w.start); setEnd(w.end); }} className={chip}>{w.title}</button>
                ))}
              </div>
            )}
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <JalaliDate label="شروع" value={start} onChange={(v) => { setStart(v); if (daysBetween(v, end) < 0) setEnd(v); }} />
          <JalaliDate label="پایان" value={end} onChange={setEnd} min={start} />
        </div>
        <p className="-mt-2 text-xs text-ink-soft">{daysBetween(start, end) >= 0 ? `${faNum(inclusiveDays(start, end))} روز` : ""}</p>
        <Field label="بودجه‌ی کل گروه (تومان، اختیاری)" inputMode="numeric" placeholder="۲۰٬۰۰۰٬۰۰۰" value={budget} onChange={(e) => setBudget(groupDigits(parseToman(e.target.value)))} />

        {trip && (
          <fieldset>
            <legend className="mb-2 text-sm font-medium text-ink-soft">وضعیت سفر</legend>
            <div className="flex flex-wrap gap-2">
              {TRIP_STATUS.map((x) => <button type="button" key={x.id} aria-pressed={status === x.id} onClick={() => setStatus(x.id)} className={chip}>{x.label}</button>)}
            </div>
          </fieldset>
        )}
        {(failure || (shown && problem)) && <p role="alert" className="text-sm text-coral-deep">{failure?.message ?? problem}</p>}
        <Button type="submit" size="lg" className="w-full" loading={busy}>{trip ? "ذخیره‌ی تغییرها" : "ساخت سفر"}</Button>
      </form>
    </Sheet>
  );
}
