"use client";
import { useState } from "react";
import { Avatar } from "@/components/ui/Avatar";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon } from "@/components/ui/Icon";
import { type Member, type TripDetail, usePacking } from "@/lib/api/hooks";
import { faNum } from "@/lib/money";

export function PackingPanel({ circleId, trip, members, canEdit }: { circleId: string; trip: TripDetail; members: Member[]; canEdit: boolean }) {
  const { list, add, patch, remove } = usePacking(circleId, trip.id);
  const [text, setText] = useState("");
  if (list.isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (list.error && !list.data) return <ErrorState message={list.error.message} onRetry={() => list.refetch()} />;
  const items = list.data ?? [];
  const done = items.filter((i) => i.done).length;
  const who = (id?: string | null) => members.find((m) => m.id === id);

  return (
    <section className="grid gap-4">
      {items.length > 0 && (
        <div className="surface rounded-2xl p-4" role="status">
          <p className="mb-2 text-sm font-semibold">{faNum(done)} از {faNum(items.length)} آماده است</p>
          <div className="h-2 overflow-hidden rounded-full bg-ink/10"><div className="h-full rounded-full bg-mint transition-[width] duration-500" style={{ width: `${(done / items.length) * 100}%` }} /></div>
        </div>
      )}
      {canEdit && (
        <form onSubmit={(e) => { e.preventDefault(); if (text.trim()) add.mutate({ title: text.trim() }, { onSuccess: () => setText("") }); }} className="flex gap-2">
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder="چیزی اضافه کن…" aria-label="وسیله‌ی جدید" maxLength={80} className="surface h-11 min-w-0 flex-1 rounded-full px-5 outline-none focus:border-ink focus:ring-4 focus:ring-ink/10" />
          <button type="submit" aria-label="افزودن" className="grid size-11 place-items-center rounded-full bg-coral text-ink transition active:scale-90"><Icon name="plus" size={20} /></button>
        </form>
      )}
      {!items.length ? <Empty title="لیست خالی است" /> : (
        <ul className="grid gap-2">
          {items.map((i) => (
            <li key={i.id} className="surface flex items-center gap-3 rounded-2xl px-3.5 py-2.5">
              <button disabled={!canEdit} role="checkbox" aria-checked={i.done} aria-label={i.title} onClick={() => patch.mutate({ item: i.id, body: { done: !i.done } })}
                className={`grid size-7 shrink-0 place-items-center rounded-full border-2 transition ${i.done ? "border-mint bg-mint text-white" : "border-ink/30"}`}>
                {i.done && <Icon name="check" size={16} />}
              </button>
              <span className={`min-w-0 flex-1 truncate ${i.done ? "text-ink-soft line-through" : "font-medium"}`}>{i.title}{(i.qty ?? 1) > 1 && <span className="ms-1 text-xs text-ink-soft">×{faNum(i.qty ?? 1)}</span>}</span>
              {canEdit ? (
                <select aria-label={`مسئول ${i.title}`} value={i.assignee ?? ""} onChange={(e) => patch.mutate({ item: i.id, body: { assignee: e.target.value || null } })}
                  className="h-9 max-w-28 rounded-full border border-line bg-sunken px-2 text-xs">
                  <option value="">بدون مسئول</option>
                  {members.map((m) => <option key={m.id} value={m.id}>{m.display_name}</option>)}
                </select>
              ) : who(i.assignee) && <Avatar name={who(i.assignee)!.display_name} size={28} />}
              {canEdit && <button onClick={() => remove.mutate(i.id)} aria-label={`حذف ${i.title}`} className="grid size-8 place-items-center rounded-full text-ink-soft hover:bg-sunken"><Icon name="x" size={16} /></button>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
