export const Empty = ({ title, hint }: { title: string; hint?: string }) => (
  <div className="animate-pop grid place-items-center gap-1 rounded-2xl border-[1.5px] border-dashed border-ink-soft/40 px-6 py-10 text-center">
    <p className="display text-xl">{title}</p>
    {hint && <p className="text-sm text-ink-soft">{hint}</p>}
  </div>
);
