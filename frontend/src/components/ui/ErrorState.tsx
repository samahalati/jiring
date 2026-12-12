import { Button } from "./Button";

/** `page.error`: say what failed, keep the user's place, offer the one obvious next step. */
export const ErrorState = ({ message, onRetry }: { message?: string; onRetry?: () => void }) => (
  <div role="alert" className="glass animate-pop grid place-items-center gap-3 rounded-3xl px-6 py-10 text-center">
    <p className="display text-xl font-bold">نشد بارگذاری کنیم</p>
    <p className="text-sm text-ink-soft">{message ?? "ارتباط با سرور برقرار نشد."}</p>
    {onRetry && <Button variant="glass" size="sm" onClick={onRetry}>تلاش دوباره</Button>}
  </div>
);
