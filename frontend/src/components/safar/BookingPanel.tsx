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
import { type Reservation, type TripDetail, useReservations, useShareReservation } from "@/lib/api/hooks";
import { jalali } from "@/lib/jalali";
import { formatToman, groupDigits, parseToman, toRial, toToman } from "@/lib/money";
import { chip, find, RES_KINDS } from "./meta";

/** Add a reservation, or edit `res` (same form). */
function ReservationSheet({ circleId, trip, res, onClose }: { circleId: string; trip: TripDetail; res?: Reservation; onClose: () => void }) {
  const { add, patch } = useReservations(circleId, trip.id);
  const save = res ? patch : add;
  const [kind, setKind] = useState(res?.kind ?? "hotel");
  const [title, setTitle] = useState(res?.title ?? "");
  const [code, setCode] = useState(res?.code ?? "");
  const [amount, setAmount] = useState(res?.amount ? groupDigits(toToman(res.amount)) : "");
  const [date, setDate] = useState(res?.date ?? trip.start_date);
  const [shown, setShown] = useState(false);
  const problem = !title.trim() ? "یک اسم برای رزرو بنویس" : null;
  return (
    <Sheet open onClose={onClose} title={res ? "ویرایش رزرو" : "رزرو جدید"}>
      <form noValidate className="grid gap-4" onSubmit={(e) => { e.preventDefault(); if (problem) return setShown(true); const body = { kind, title, code, date, amount: amount ? toRial(parseToman(amount)) : 0 }; if (res) patch.mutate({ item: res.id, body }, { onSuccess: onClose }); else add.mutate(body, { onSuccess: onClose }); }}>
        <div className="flex flex-wrap gap-2" role="group" aria-label="نوع رزرو">
          {RES_KINDS.map((k) => <button type="button" key={k.id} aria-pressed={kind === k.id} onClick={() => setKind(k.id)} className={chip}><Icon name={k.icon} size={16} /> {k.label}</button>)}
        </div>
        <Field label="عنوان" placeholder="ویلای رامسر، قطار تهران–مشهد…" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={100} autoFocus />
        <Field label="مبلغ کل (تومان)" inputMode="numeric" value={amount} onChange={(e) => setAmount(groupDigits(parseToman(e.target.value)))} placeholder="۰" hint="برای تقسیم بین اعضا بعداً می‌توانی آن را به دفتر خرج‌ها ببری." />
        <JalaliDate label="تاریخ" value={date} onChange={setDate} min={trip.start_date} />
        <Field label="کد رزرو / شماره بلیت" dir="ltr" value={code} onChange={(e) => setCode(e.target.value)} maxLength={40} />
        {(save.error || (shown && problem)) && <p role="alert" className="text-sm text-coral-deep">{save.error?.message ?? problem}</p>}
        <Button type="submit" size="lg" loading={save.isPending}>{res ? "ذخیره" : "ثبت رزرو"}</Button>
      </form>
    </Sheet>
  );
}

export function BookingPanel({ circleId, trip, canEdit }: { circleId: string; trip: TripDetail; canEdit: boolean }) {
  const { list, remove } = useReservations(circleId, trip.id);
  const share = useShareReservation(circleId, trip.id);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Reservation | null>(null);
  if (list.isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (list.error && !list.data) return <ErrorState message={list.error.message} onRetry={() => list.refetch()} />;
  return (
    <section className="grid gap-4">
      {canEdit && <Button variant="surface" className="justify-self-start" onClick={() => setAdding(true)}><Icon name="plus" size={18} /> رزرو جدید</Button>}
      {!list.data?.length ? <Empty title="رزروی ثبت نشده" hint="هتل، بلیت و… را اینجا نگه دار و هزینه‌اش را با یک لمس بین اعضا تقسیم کن." /> : (
        <ul className="grid gap-3">
          {list.data.map((r) => {
            const k = find(RES_KINDS, r.kind);
            return (
              <li key={r.id} className="surface grid gap-2 rounded-3xl p-4">
                <div className="flex items-center gap-3">
                  <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-sunken text-ink"><Icon name={k.icon} /></span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold">{r.title}</p>
                    <p className="truncate text-xs text-ink-soft">{k.label}{r.date && ` · ${jalali(r.date)}`}</p>
                  </div>
                  {!!r.amount && <span className="font-bold tabular-nums">{formatToman(r.amount)}</span>}
                </div>
                {r.code && <p className="text-xs text-ink-soft">کد: <bdo dir="ltr" className="font-mono font-semibold text-ink">{r.code}</bdo></p>}
                <div className="flex flex-wrap items-center gap-2">
                  {r.expense ? <span className="inline-flex items-center gap-1 rounded-full bg-mint-tint px-3 py-1 text-xs font-bold text-mint"><Icon name="check" size={14} /> در دفتر خرج‌ها ثبت شد</span>
                    : canEdit && !!r.amount && <Button size="sm" onClick={() => share.mutate(r.id)} loading={share.isPending && share.variables === r.id}><Icon name="coins" size={16} /> تقسیم بین همه</Button>}
                  {canEdit && !r.expense && <button onClick={() => setEditing(r)} className="mt-2 inline-flex items-center gap-1 px-2 py-1.5 text-xs font-semibold text-ink-soft"><Icon name="edit" size={14} /> ویرایش</button>}
                  {canEdit && !r.expense && <InlineConfirm icon={<Icon name="trash" size={14} />} label="حذف" confirmLabel="بله، حذف شود" onConfirm={() => remove.mutate(r.id)} />}
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {share.error && <p role="alert" className="text-sm text-coral-deep">{share.error.message}</p>}
      {adding && <ReservationSheet circleId={circleId} trip={trip} onClose={() => setAdding(false)} />}
      {editing && <ReservationSheet circleId={circleId} trip={trip} res={editing} onClose={() => setEditing(null)} />}
    </section>
  );
}
