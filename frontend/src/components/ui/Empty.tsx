export const Empty = ({ title, hint }: { title: string; hint?: string }) => (
  <div className="surface animate-pop grid place-items-center gap-1 rounded-2xl px-6 py-10 text-center">
    <span className="empty-art mb-2" aria-hidden />
    <p className="display text-xl">{title}</p>
    {hint && <p className="text-sm text-ink-soft">{hint}</p>}
  </div>
);
