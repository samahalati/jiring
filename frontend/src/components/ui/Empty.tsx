export const Empty = ({ title, hint }: { title: string; hint?: string }) => (
  <div className="surface animate-pop grid place-items-center gap-1 rounded-2xl px-6 py-10 text-center">
    {/* eslint-disable-next-line @next/next/no-img-element -- a tiny decorative SVG, nothing to optimise */}
    <img src="/art/empty.svg" alt="" width={128} height={90} className="mb-2" />
    <p className="display text-xl">{title}</p>
    {hint && <p className="text-sm text-ink-soft">{hint}</p>}
  </div>
);
