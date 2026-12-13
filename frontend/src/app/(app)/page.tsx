"use client";
import { useHydrated } from "@/lib/hydrated";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { Onboarding } from "@/components/Onboarding";
import { Sheet } from "@/components/ui/Sheet";
import { useCircles, useCreateCircle, useMe, useUpdateMe } from "@/lib/api/hooks";
import { jalali } from "@/lib/jalali";

function NamePrompt() {
  const { data: me } = useMe();
  const update = useUpdateMe();
  const [name, setName] = useState("");
  if (!me || me.display_name) return null;
  return (
    <form className="surface animate-pop flex items-end gap-3 rounded-3xl p-4" onSubmit={(e) => { e.preventDefault(); update.mutate(name); }}>
      <Field label="دوستانت تو را با چه اسمی ببینند؟" className="flex-1" value={name} onChange={(e) => setName(e.target.value)} maxLength={60} />
      <Button type="submit" loading={update.isPending} disabled={!name.trim()}>ذخیره</Button>
    </form>
  );
}

export default function Home() {
  const hydrated = useHydrated();
  const { data, isLoading, error, refetch } = useCircles();
  const create = useCreateCircle();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  // Decided once, from the first answer: creating the circle mid-wizard must not unmount the wizard.
  const [wizard, setWizard] = useState<boolean | null>(null);
  useEffect(() => { if (wizard === null && data) setWizard(data.length === 0); }, [data, wizard]);

  if (wizard) return <main className="grid grid-cols-[minmax(0,1fr)] gap-6"><Onboarding onSkip={() => setWizard(false)} /></main>;

  return (
    <main className="grid grid-cols-[minmax(0,1fr)] gap-6">
      <NamePrompt />
      <div className="flex items-end justify-between">
        <div>
          <h1 className="display text-2xl sm:text-3xl">حلقه‌های من</h1>
          <p className="text-ink-soft">دوست‌ها، خانواده، سفر، هم‌خانه‌ای‌ها.</p>
        </div>
        <Button onClick={() => setOpen(true)}><Icon name="plus" size={18} /> حلقه‌ی جدید</Button>
      </div>

      {isLoading || !hydrated ? (
        <div className="grid place-items-center py-16"><Dots /></div>
      ) : error && !data ? (
        <ErrorState message={error.message} onRetry={() => refetch()} />
      ) : data?.length ? (
        <ul className="surface divide-y divide-line overflow-hidden rounded-2xl">
          {data.map((c) => (
            <li key={c.id}>
              <Link href={`/circles/${c.id}`} className="flex items-center gap-3 px-4 py-4 transition hover:bg-canvas">
                <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-sunken text-ink"><Icon name="users" /></span>
                <span className="min-w-0 flex-1">
                  <span className="display block truncate text-lg">{c.name}</span>
                  <span className="block text-xs text-ink-soft">از {jalali(c.created_at)}</span>
                </span>
                <Icon name="back" size={18} className="rotate-180 text-ink-soft" />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <Empty title="هنوز حلقه‌ای نداری" hint="یک حلقه بساز و دوستانت را دعوت کن." />
      )}

      <Sheet open={open} onClose={() => setOpen(false)} title="حلقه‌ی جدید">
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            create.mutate(name, { onSuccess: () => { setOpen(false); setName(""); } });
          }}
        >
          <Field label="نام حلقه" placeholder="مثلاً سفر شمال ۱۴۰۵" value={name} onChange={(e) => setName(e.target.value)} error={create.error?.message} autoFocus />
          <Button type="submit" loading={create.isPending} disabled={!name.trim()}>بساز</Button>
        </form>
      </Sheet>
    </main>
  );
}
