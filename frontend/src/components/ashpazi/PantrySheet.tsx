"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { JalaliDate } from "@/components/ui/JalaliDate";
import { Sheet } from "@/components/ui/Sheet";
import { type PantryItem, usePantryActions } from "@/lib/api/hooks";
import { fmtQty, type Unit } from "@/lib/ashpazi";
import { addDays, todayIso } from "@/lib/jdate";
import { faNum, parseToman } from "@/lib/money";

const QUICK: Record<Unit, number[]> = { g: [250, 500, 1000], ml: [250, 500, 1000], piece: [1, 6, 12] };
const chip = "rounded-full border border-white/70 bg-white/60 px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white";

/** Add an ingredient to my pantry, or edit `item`. Quantities are in the ingredient's own unit. */
export function PantrySheet({ circleId, ingredient, item, onClose }: { circleId: string; ingredient: { id: string; name: string; unit: string }; item?: PantryItem; onClose: () => void }) {
  const unit = ingredient.unit as Unit;
  const { put } = usePantryActions(circleId);
  const [qty, setQty] = useState(item?.qty ?? QUICK[unit][1]!);
  const [expires, setExpires] = useState(Boolean(item?.expires_on));
  const [date, setDate] = useState(item?.expires_on ?? addDays(todayIso(), 7));
  const [shared, setShared] = useState(item?.shared ?? true);
  return (
    <Sheet open onClose={onClose} title={ingredient.name}>
      <form noValidate className="grid gap-4" onSubmit={(e) => { e.preventDefault(); if (qty > 0) put.mutate({ ingredient: ingredient.id, qty, expires_on: expires ? date : null, shared }, { onSuccess: onClose }); }}>
        <div className="flex flex-wrap gap-2" role="group" aria-label="مقدار پیشنهادی">
          {QUICK[unit].map((q) => <button type="button" key={q} aria-pressed={qty === q} onClick={() => setQty(q)} className={chip}>{fmtQty(q, unit)}</button>)}
        </div>
        <Field label={`مقدار (${unit === "g" ? "گرم" : unit === "ml" ? "میلی‌لیتر" : "عدد"})`} inputMode="numeric" value={qty ? faNum(qty).replace(/٬/g, "") : ""} onChange={(e) => setQty(parseToman(e.target.value))} />
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={expires} onChange={(e) => setExpires(e.target.checked)} className="size-5 accent-[#ff4f70]" /> تاریخ انقضا دارد</label>
        {expires && <JalaliDate label="تاریخ انقضا" value={date} onChange={setDate} min={todayIso()} />}
        <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={shared} onChange={(e) => setShared(e.target.checked)} className="mt-0.5 size-5 accent-[#ff4f70]" /><span>با اعضای حلقه به اشتراک بگذار <span className="block text-xs text-ink-soft">اعضا می‌بینند چه داری و در «همه‌ی اعضا» حساب می‌شود.</span></span></label>
        {put.error && <p role="alert" className="text-sm text-coral-deep">{put.error.message}</p>}
        <Button type="submit" size="lg" disabled={qty <= 0} loading={put.isPending}>{item ? "ذخیره" : "اضافه به آشپزخانه"}</Button>
      </form>
    </Sheet>
  );
}
