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
    <form className="glass animate-pop flex items-end gap-3 rounded-3xl p-4" onSubmit={(e) => { e.preventDefault(); update.mutate(name); }}>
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

  if (wizard) return <main className="grid gap-6"><Onboarding onSkip={() => setWizard(false)} /></main>;

  return (
    <main className="grid gap-6">
      <NamePrompt />
      <div className="flex items-end justify-between">
        <div>
          <h1 className="display reveal text-4xl font-extrabold">حلقه‌های من</h1>
          <p className="text-ink-soft">دوست‌ها، خانواده، سفر، هم‌خانه‌ای‌ها.</p>
        </div>
        <Button onClick={() => setOpen(true)}><Icon name="plus" size={18} /> حلقه‌ی جدید</Button>
      </div>

      {isLoading || !hydrated ? (
        <div className="grid place-items-center py-16"><Dots /></div>
      ) : error && !data ? (
        <ErrorState message={error.message} onRetry={() => refetch()} />
      ) : data?.length ? (
        <ul className="grid gap-3 sm:grid-cols-2">
          {data.map((c, i) => (
            <li key={c.id} className="animate-rise" style={{ animationDelay: `${i * 60}ms` }}>
              <Link href={`/circles/${c.id}`} className="glass group grid gap-2 rounded-3xl p-5 transition duration-300 ease-[var(--ease-spring)] hover:-translate-y-1 hover:rounded-[2rem]">
                <span className="grid size-11 place-items-center rounded-2xl bg-ink text-coral"><Icon name="users" /></span>
                <span className="display text-xl font-bold">{c.name}</span>
                <span className="text-xs text-ink-soft">از {jalali(c.created_at)}</span>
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
