export const Empty = ({ title, hint }: { title: string; hint?: string }) => (
  <div className="glass animate-pop grid place-items-center gap-1 rounded-3xl px-6 py-12 text-center">
    <p className="display text-xl font-bold">{title}</p>
    {hint && <p className="text-sm text-ink-soft">{hint}</p>}
  </div>
);
