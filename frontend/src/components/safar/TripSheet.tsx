"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { JalaliDate } from "@/components/ui/JalaliDate";
import { Sheet } from "@/components/ui/Sheet";
import { type TripIn, useCreateTrip, useNowruz } from "@/lib/api/hooks";
import { daysBetween, inclusiveDays, nowruzIso, upcomingNowruzYear } from "@/lib/jdate";
import { faNum, groupDigits, parseToman, toRial } from "@/lib/money";
import { chip, TRIP_KINDS } from "./meta";

const today = () => new Date().toISOString().slice(0, 10);

export function TripSheet({ circleId, open, onClose, nowruz }: { circleId: string; open: boolean; onClose: () => void; nowruz?: boolean }) {
  const router = useRouter();
  const create = useCreateTrip(circleId);
  const year = upcomingNowruzYear();
  const windows = useNowruz(nowruz ? year : undefined);
  const [title, setTitle] = useState(nowruz ? "سفر نوروزی" : "");
  const [destination, setDestination] = useState("");
  const [kind, setKind] = useState<string>("shomal");
  const [start, setStart] = useState(nowruz ? nowruzIso(year) : today());
  const [end, setEnd] = useState(nowruz ? nowruzIso(year) : today());
  const [budget, setBudget] = useState("");
  const [shown, setShown] = useState(false);
  const problem = !title.trim() ? "اسم سفر را بنویس" : daysBetween(start, end) < 0 ? "پایان سفر نباید قبل از شروعش باشد" : null;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (problem) return setShown(true);
    const body: TripIn = { title, destination, kind: kind as TripIn["kind"], start_date: start, end_date: end, budget: budget ? toRial(parseToman(budget)) : null, with_packing: true };
    create.mutate(body, { onSuccess: (t) => { onClose(); router.push(`/circles/${circleId}/trips/${t.id}`); } });
  }

  return (
    <Sheet open={open} onClose={onClose} title={nowruz ? "سفر نوروزی" : "سفر جدید"}>
      <form onSubmit={submit} className="grid gap-5" noValidate>
        <Field label="اسم سفر" placeholder="مثلاً عید در شمال" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={80} autoFocus />
        <Field label="مقصد" placeholder="رامسر، یزد، کلاردشت…" value={destination} onChange={(e) => setDestination(e.target.value)} maxLength={80} />
        <fieldset>
          <legend className="mb-2 text-sm font-medium text-ink-soft">چه جور سفری؟ <span className="text-xs">(لیست وسایل پیشنهادی بر همین اساس ساخته می‌شود)</span></legend>
          <div className="flex flex-wrap gap-2">
            {TRIP_KINDS.map((k) => <button type="button" key={k.id} aria-pressed={kind === k.id} onClick={() => setKind(k.id)} className={chip}><Icon name={k.icon} size={16} /> {k.label}</button>)}
          </div>
        </fieldset>

        {nowruz && windows.data && (
          <fieldset>
            <legend className="mb-2 text-sm font-medium text-ink-soft">بازه‌ی پیشنهادی نوروز {faNum(year).replace(/٬/g, "")}</legend>
            <div className="flex flex-wrap gap-2">
              {windows.data.windows.map((w) => (
                <button type="button" key={w.key} aria-pressed={start === w.start && end === w.end} onClick={() => { setStart(w.start); setEnd(w.end); }} className={chip}>{w.title}</button>
              ))}
            </div>
          </fieldset>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <JalaliDate label="شروع" value={start} onChange={(v) => { setStart(v); if (daysBetween(v, end) < 0) setEnd(v); }} />
          <JalaliDate label="پایان" value={end} onChange={setEnd} min={start} />
        </div>
        <p className="-mt-2 text-xs text-ink-soft">{daysBetween(start, end) >= 0 ? `${faNum(inclusiveDays(start, end))} روز` : ""}</p>
        <Field label="بودجه‌ی کل گروه (تومان، اختیاری)" inputMode="numeric" placeholder="۲۰٬۰۰۰٬۰۰۰" value={budget} onChange={(e) => setBudget(groupDigits(parseToman(e.target.value)))} />

        {(create.error || (shown && problem)) && <p role="alert" className="text-sm text-coral-deep">{create.error?.message ?? problem}</p>}
        <Button type="submit" size="lg" className="w-full" loading={create.isPending}>ساخت سفر</Button>
      </form>
    </Sheet>
  );
}
