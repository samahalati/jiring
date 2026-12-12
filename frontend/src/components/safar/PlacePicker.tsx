"use client";
import { useEffect, useId, useState } from "react";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { usePlaces } from "@/lib/api/hooks";

type Place = { title: string; address: string; lat: number; lng: number };

/** Free-text place that upgrades to suggestions (and exact coordinates for the map) when the server
 * has a place-search provider configured. With none, it is exactly a plain text field. */
export function PlacePicker({ value, pinned, onText, onPick }: { value: string; pinned: boolean; onText: (v: string) => void; onPick: (p: Place) => void }) {
  const listId = useId();
  const [term, setTerm] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setTerm(value.trim()), 300); // debounce: one request per pause, not per key
    return () => clearTimeout(t);
  }, [value]);
  const { data } = usePlaces(pinned ? "" : term);
  const results = data?.enabled && !pinned ? data.results : [];

  return (
    <div className="grid gap-2">
      <Field label="مکان (برای نقشه)" placeholder="نام جای مورد نظر" value={value} onChange={(e) => onText(e.target.value)} maxLength={120}
        hint={pinned ? "روی نقشه ثبت شد ✓" : data?.enabled ? "با تایپ، پیشنهاد مکان می‌بینی" : undefined}
        role={results.length ? "combobox" : undefined} aria-expanded={results.length ? true : undefined} aria-controls={results.length ? listId : undefined} autoComplete="off" />
      {results.length > 0 && (
        <ul id={listId} role="listbox" aria-label="پیشنهاد مکان" className="grid gap-1 rounded-2xl bg-white/70 p-1">
          {results.map((r) => (
            <li key={`${r.lat},${r.lng}`} role="option" aria-selected={false}>
              <button type="button" onClick={() => onPick(r)} className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-start text-sm transition hover:bg-white active:scale-[0.99]">
                <Icon name="map" size={16} />
                <span className="min-w-0 flex-1"><span className="block truncate font-medium">{r.title}</span><span className="block truncate text-xs text-ink-soft">{r.address}</span></span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
