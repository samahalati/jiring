"use client";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { Sheet } from "@/components/ui/Sheet";
import { type Member, type Poll, type TripDetail, usePollActions, usePolls } from "@/lib/api/hooks";
import { faNum } from "@/lib/money";
import { can } from "@/lib/rbac";

function PollSheet({ circleId, tripId, onClose }: { circleId: string; tripId: string; onClose: () => void }) {
  const { create } = usePollActions(circleId, tripId);
  const [question, setQuestion] = useState("");
  const [options, setOptions] = useState(["", ""]);
  const [multiple, setMultiple] = useState(false);
  const [shown, setShown] = useState(false);
  const clean = options.map((o) => o.trim()).filter(Boolean);
  const problem = !question.trim() ? "سؤال را بنویس" : new Set(clean).size < 2 ? "حداقل دو گزینه‌ی متفاوت لازم است" : null;
  return (
    <Sheet open onClose={onClose} title="نظرسنجی جدید">
      <form noValidate className="grid gap-4" onSubmit={(e) => { e.preventDefault(); if (problem) return setShown(true); create.mutate({ question, options: clean, multiple }, { onSuccess: onClose }); }}>
        <Field label="سؤال" placeholder="کجا بریم؟" value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={140} autoFocus />
        {options.map((o, i) => <Field key={i} label={`گزینه‌ی ${faNum(i + 1)}`} value={o} onChange={(e) => setOptions(options.map((x, j) => (j === i ? e.target.value : x)))} maxLength={80} />)}
        {options.length < 8 && <Button type="button" variant="surface" size="sm" onClick={() => setOptions([...options, ""])}><Icon name="plus" size={16} /> گزینه‌ی دیگر</Button>}
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={multiple} onChange={(e) => setMultiple(e.target.checked)} className="size-5 accent-[#ff4f70]" /> چند گزینه قابل انتخاب باشد</label>
        {(create.error || (shown && problem)) && <p role="alert" className="text-sm text-coral-deep">{create.error?.message ?? problem}</p>}
        <Button type="submit" size="lg" loading={create.isPending}>ساخت نظرسنجی</Button>
      </form>
    </Sheet>
  );
}

function PollCard({ poll, circleId, tripId, members, canClose }: { poll: Poll; circleId: string; tripId: string; members: Member[]; canClose: boolean }) {
  const { vote, close, remove } = usePollActions(circleId, tripId);
  const total = poll.options.reduce((s, o) => s + o.votes, 0);
  const mine = new Set(poll.my_votes);
  const toggle = (id: string) => {
    const next = poll.multiple ? (mine.has(id) ? [...mine].filter((x) => x !== id) : [...mine, id]) : mine.has(id) ? [] : [id];
    vote.mutate({ poll: poll.id, option_ids: next });
  };
  const lead = Math.max(...poll.options.map((o) => o.votes));
  return (
    <article className="surface grid gap-3 rounded-3xl p-4">
      <div className="flex items-start justify-between gap-2">
        <h3 className="font-bold">{poll.question}</h3>
        {poll.closed && <span className="shrink-0 rounded-full bg-ink/10 px-2.5 py-1 text-xs">بسته شد</span>}
      </div>
      <ul className="grid gap-2">
        {poll.options.map((o) => {
          const pct = total ? (o.votes / total) * 100 : 0;
          const names = o.voters.map((v) => members.find((m) => m.id === v)?.display_name).filter(Boolean).join("، ");
          return (
            <li key={o.id}>
              <button disabled={poll.closed || vote.isPending} aria-pressed={mine.has(o.id)} onClick={() => toggle(o.id)}
                className="relative flex w-full items-center justify-between gap-3 overflow-hidden rounded-2xl border border-line bg-sunken px-4 py-3 text-start transition active:scale-[0.99] aria-pressed:border-ink">
                <span className={`absolute inset-y-0 start-0 transition-[width] duration-500 ${poll.closed && o.votes === lead && lead > 0 ? "bg-mint-tint" : "bg-coral-tint"}`} style={{ width: `${pct}%` }} aria-hidden />
                <span className="relative flex items-center gap-2 font-medium">{mine.has(o.id) && <Icon name="check" size={16} />}{o.label}</span>
                <span className="relative text-sm font-bold tabular-nums">{faNum(o.votes)}</span>
              </button>
              {names && <p className="mt-1 ps-2 text-xs text-ink-soft">{names}</p>}
            </li>
          );
        })}
      </ul>
      {vote.error && <p role="alert" className="text-sm text-coral-deep">{vote.error.message}</p>}
      {canClose && (
        <div className="flex flex-wrap items-center gap-2">
          {!poll.closed && <Button variant="ghost" size="sm" onClick={() => close.mutate(poll.id)} loading={close.isPending}>بستن نظرسنجی</Button>}
          <InlineConfirm icon={<Icon name="trash" size={14} />} label="حذف" confirmLabel="بله، حذف شود" onConfirm={() => remove.mutate(poll.id)} />
        </div>
      )}
    </article>
  );
}

export function PollsPanel({ circleId, trip, members }: { circleId: string; trip: TripDetail; members: Member[] }) {
  const { data, isLoading, error, refetch } = usePolls(circleId, trip.id);
  const [adding, setAdding] = useState(false);
  const me = members.find((m) => m.is_me);
  const canEdit = can(me?.role, "member");
  if (isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (error) return <ErrorState message={error.message} onRetry={() => refetch()} />;
  return (
    <section className="grid gap-4">
      {canEdit && <Button variant="surface" className="justify-self-start" onClick={() => setAdding(true)}><Icon name="plus" size={18} /> نظرسنجی جدید</Button>}
      {!data?.length ? <Empty title="نظرسنجی‌ای نیست" hint="برای تصمیم‌های گروهی، مثل مقصد یا ساعت حرکت، رأی‌گیری کنید." /> : (
        <div className="grid gap-3">{data.map((p) => <PollCard key={p.id} poll={p} circleId={circleId} tripId={trip.id} members={members} canClose={can(me?.role, "admin") || p.created_by === me?.id} />)}</div>
      )}
      {adding && <PollSheet circleId={circleId} tripId={trip.id} onClose={() => setAdding(false)} />}
    </section>
  );
}
