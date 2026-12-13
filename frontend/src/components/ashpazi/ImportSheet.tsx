"use client";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Sheet } from "@/components/ui/Sheet";
import { type RecipeDraft, useImportJob, useStartImport } from "@/lib/api/hooks";

const SLOW_MS = 45_000;
const host = (url: string) => new URL(url).hostname;

/** Find a recipe on the web by name (pick one of the links) or by pasting a link; the result goes
 * to the recipe form as a draft to review: nothing is saved until the person confirms. */
export function ImportSheet({ circleId, canSearch, onDraft, onClose }: { circleId: string; canSearch: boolean; onDraft: (d: RecipeDraft) => void; onClose: () => void }) {
  const [text, setText] = useState("");
  const [jobId, setJobId] = useState<string>();
  const [slow, setSlow] = useState(false);
  const start = useStartImport(circleId);
  const { data: job } = useImportJob(circleId, jobId);
  const pending = start.isPending || (!!jobId && (!job || job.status === "pending"));
  const asLink = /^https?:\/\//i.test(text.trim());

  useEffect(() => {
    if (job?.draft) onDraft(job.draft);
  }, [job?.draft, onDraft]);
  useEffect(() => {
    setSlow(false);
    if (!pending) return;
    const t = setTimeout(() => setSlow(true), SLOW_MS);
    return () => clearTimeout(t);
  }, [pending, jobId]);

  function run(body: { query?: string; url?: string }) {
    start.mutate(body, { onSuccess: (j) => setJobId(j.id) });
  }
  function submit(e: React.FormEvent) {
    e.preventDefault();
    const v = text.trim();
    if (v) run(asLink ? { url: v } : { query: v });
  }
  const error = start.error?.message ?? (job?.status === "failed" ? job.error : null);

  return (
    <Sheet open onClose={onClose} title="دستور پخت از وب">
      <div className="grid gap-4">
        <form onSubmit={submit} noValidate className="grid gap-3">
          <Field
            label={canSearch ? "اسم غذا یا لینک دستور" : "لینک دستور"}
            hint={canSearch ? "مثلاً «کوکو سبزی» یا لینک یک صفحه‌ی دستور پخت" : "لینک صفحه‌ی دستور پخت را بگذار"}
            value={text}
            onChange={(e) => setText(e.target.value)}
            dir="auto"
            maxLength={500}
            autoFocus
          />
          <Button type="submit" size="lg" loading={pending} disabled={!text.trim() || (!canSearch && !asLink)}>{asLink || !canSearch ? "بخوان" : "جستجو"}</Button>
        </form>
        {pending && <p role="status" className="text-sm text-ink-soft">{slow ? "کمی طول کشید؛ هنوز دارم می‌خوانم…" : "در حال خواندن از وب…"}</p>}
        {error && <p role="alert" className="text-sm text-bad">{error}</p>}
        {job?.status === "ready" && job.candidates.length > 0 && !job.draft && (
          <ul className="grid gap-2" aria-label="نتیجه‌ها">
            {job.candidates.map((c) => (
              <li key={c.url}>
                <button disabled={pending} onClick={() => run({ url: c.url })} className="surface grid w-full gap-0.5 rounded-2xl px-4 py-3 text-start transition active:scale-[0.99] disabled:opacity-50">
                  <span className="font-semibold">{c.title}</span>
                  <span dir="ltr" className="text-start text-xs text-ink-soft">{host(c.url)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Sheet>
  );
}
