"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { JalaliDate } from "@/components/ui/JalaliDate";
import { Sheet } from "@/components/ui/Sheet";
import { type Itinerary, type TripDetail, useItinerary, useNowruz } from "@/lib/api/hooks";
import { jalali } from "@/lib/jalali";
import { eachDay, inclusiveDays } from "@/lib/jdate";
import { faNum, formatToman, groupDigits, parseToman, toRial, toToman } from "@/lib/money";
import { chip, find, geoLink, ITEM_KINDS, mapLink } from "./meta";
import { PlacePicker } from "./PlacePicker";

/** Add an item on `day`, or edit `item` (same form). */
function ItemSheet({ circleId, trip, day, item, onClose }: { circleId: string; trip: TripDetail; day: string; item?: Itinerary; onClose: () => void }) {
  const { add, patch } = useItinerary(circleId, trip.id);
  const save = item ? patch : add;
  const [d, setD] = useState(day);
  const [title, setTitle] = useState(item?.title ?? "");
  const [place, setPlace] = useState(item?.place ?? "");
  const [coords, setCoords] = useState<{ lat: number | null; lng: number | null }>({ lat: item?.lat ?? null, lng: item?.lng ?? null });
  const [time, setTime] = useState(item?.time?.slice(0, 5) ?? "");
  const [kind, setKind] = useState(item?.kind ?? "sight");
  const [cost, setCost] = useState(item?.est_cost ? groupDigits(toToman(item.est_cost)) : "");
  const [shown, setShown] = useState(false);
  const problem = !title.trim() ? "اسم برنامه را بنویس" : d < trip.start_date || d > trip.end_date ? "روز باید داخل بازه‌ی سفر باشد" : null;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (problem) return setShown(true);
    const body = { day: d, title, place, ...coords, kind, time: time || null, est_cost: cost ? toRial(parseToman(cost)) : 0 };
    if (item) patch.mutate({ item: item.id, body }, { onSuccess: onClose });
    else add.mutate(body, { onSuccess: onClose });
  }
  return (
    <Sheet open onClose={onClose} title={item ? "ویرایش برنامه" : "برنامه‌ی جدید"}>
      <form onSubmit={submit} className="grid gap-4" noValidate>
        <Field label="چه کار می‌کنیم؟" placeholder="صبحانه در ساحل، بازدید از تله‌کابین…" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={100} autoFocus />
        <div className="flex flex-wrap gap-2" role="group" aria-label="نوع برنامه">
          {ITEM_KINDS.map((k) => <button type="button" key={k.id} aria-pressed={kind === k.id} onClick={() => setKind(k.id)} className={chip}><Icon name={k.icon} size={16} /> {k.label}</button>)}
        </div>
        <JalaliDate label="روز" value={d} onChange={setD} min={trip.start_date} />
        <div className="grid grid-cols-2 gap-3">
          <Field label="ساعت (اختیاری)" type="time" dir="ltr" value={time} onChange={(e) => setTime(e.target.value)} />
          <Field label="هزینه‌ی تخمینی (تومان)" inputMode="numeric" value={cost} onChange={(e) => setCost(groupDigits(parseToman(e.target.value)))} placeholder="۰" />
        </div>
        <PlacePicker value={place} pinned={coords.lat != null} onText={(v) => { setPlace(v); setCoords({ lat: null, lng: null }); }} onPick={(pl) => { setPlace(pl.title); setCoords({ lat: pl.lat, lng: pl.lng }); if (!title.trim()) setTitle(pl.title); }} />
        {(save.error || (shown && problem)) && <p role="alert" className="text-sm text-coral-deep">{save.error?.message ?? problem}</p>}
        <Button type="submit" size="lg" loading={save.isPending}>{item ? "ذخیره" : "افزودن"}</Button>
      </form>
    </Sheet>
  );
}

export function ItineraryPanel({ circleId, trip, canEdit }: { circleId: string; trip: TripDetail; canEdit: boolean }) {
  const { list, remove } = useItinerary(circleId, trip.id);
  const [adding, setAdding] = useState<string | null>(null);
  const [editing, setEditing] = useState<Itinerary | null>(null);
  const holidays = new Set(useNowruz(Number(trip.start_date.slice(0, 4)) - 621).data?.holidays); // Gregorian spring year → the Jalali year that begins in it
  if (list.isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (list.error && !list.data) return <ErrorState message={list.error.message} onRetry={() => list.refetch()} />;
  const byDay = new Map<string, Itinerary[]>();
  for (const i of list.data ?? []) byDay.set(i.day, [...(byDay.get(i.day) ?? []), i]);
  const days = eachDay(trip.start_date, trip.end_date);

  return (
    <section className="grid gap-4">
      {!list.data?.length && <Empty title="برنامه‌ای نیست" hint={canEdit ? "هر روز را با چند برنامه پر کن؛ هزینه‌ها در بودجه حساب می‌شود." : undefined} />}
      {days.map((day, idx) => (
        <div key={day} className="grid gap-2">
          <div className="flex items-center justify-between">
            <h3 className="display text-lg font-extrabold">روز {faNum(idx + 1)} <span className="text-sm font-medium text-ink-soft">· {jalali(day)}</span>{holidays.has(day) && <span className="ms-2 rounded-full bg-coral/20 px-2 py-0.5 text-xs font-bold text-coral-deep">تعطیل نوروز</span>}</h3>
            {canEdit && <button onClick={() => setAdding(day)} className="grid size-9 place-items-center rounded-full bg-white/60 transition active:scale-90" aria-label={`افزودن برنامه برای روز ${faNum(idx + 1)}`}><Icon name="plus" size={18} /></button>}
          </div>
          {(byDay.get(day) ?? []).map((i) => {
            const k = find(ITEM_KINDS, i.kind);
            return (
              <article key={i.id} className="glass grid gap-1 rounded-2xl p-3.5">
                <div className="flex items-center gap-3">
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-ink text-coral"><Icon name={k.icon} size={20} /></span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold">{i.title}</p>
                    <p className="truncate text-xs text-ink-soft">{[i.time && faNum(Number(i.time.slice(0, 2))) + ":" + i.time.slice(3, 5).replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[+d]!), i.place].filter(Boolean).join(" · ") || k.label}</p>
                  </div>
                  {!!i.est_cost && <span className="text-sm font-bold tabular-nums">{formatToman(i.est_cost)}</span>}
                </div>
                <div className="flex items-center gap-3 ps-[3.25rem] text-xs">
                  <a href={mapLink(i)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-semibold text-ink-soft underline-offset-4 hover:underline"><Icon name="map" size={14} /> نقشه</a>
                  {geoLink(i) && <a href={geoLink(i)!} className="inline-flex items-center gap-1 font-semibold text-ink-soft underline-offset-4 hover:underline"><Icon name="trip" size={14} /> مسیریابی</a>}
                  {canEdit && <button onClick={() => setEditing(i)} className="inline-flex items-center gap-1 font-semibold text-ink-soft"><Icon name="edit" size={14} /> ویرایش</button>}
                  {canEdit && <InlineConfirm icon={<Icon name="trash" size={14} />} label="حذف" confirmLabel="بله، حذف شود" onConfirm={() => remove.mutate(i.id)} />}
                </div>
              </article>
            );
          })}
        </div>
      ))}
      <p className="text-center text-xs text-ink-soft">{faNum(inclusiveDays(trip.start_date, trip.end_date))} روز سفر</p>
      {adding && <ItemSheet circleId={circleId} trip={trip} day={adding} onClose={() => setAdding(null)} />}
      {editing && <ItemSheet circleId={circleId} trip={trip} day={editing.day} item={editing} onClose={() => setEditing(null)} />}
    </section>
  );
}
