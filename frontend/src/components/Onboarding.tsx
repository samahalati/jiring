"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Icon, type IconName } from "@/components/ui/Icon";
import { useCreateCircle, useMe, useUpdateMe } from "@/lib/api/hooks";

const IDEAS = ["خانه", "سفر", "دورهمی دوستان"];
const FIRST: { tab: string; icon: IconName; title: string; hint: string }[] = [
  { tab: "expenses", icon: "wallet", title: "ثبت اولین هزینه", hint: "شام، اجاره یا هر خرجی که باید تقسیم شود" },
  { tab: "trips", icon: "trip", title: "برنامه‌ریزی یک سفر", hint: "تاریخ، برنامه‌ی روزها و وسایل لازم" },
  { tab: "cook", icon: "pot", title: "پیدا کردن غذا", hint: "مواد خانه را بزن، پیشنهاد بگیر" },
];

/** First run, three short steps: name (only if missing) → circle → what to do first. Each step has
 * one decision, and the last drops the user on the module's designed empty state, not a blank page. */
export function Onboarding({ onSkip }: { onSkip: () => void }) {
  const router = useRouter();
  const { data: me } = useMe();
  const update = useUpdateMe();
  const create = useCreateCircle();
  const needsName = !!me && !me.display_name;
  const [step, setStep] = useState<"name" | "circle" | "first">(needsName ? "name" : "circle");
  const [name, setName] = useState("");
  const [circleName, setCircleName] = useState("");
  const [circleId, setCircleId] = useState("");
  const current = step === "name" || needsName ? "name" : step;
  const index = { name: 1, circle: 2, first: 3 }[current];

  return (
    <section className="glass animate-pop grid gap-5 rounded-[2rem] p-6 sm:p-8" aria-label="شروع کار">
      <div className="flex items-center justify-between text-xs text-ink-soft">
        <span aria-live="polite">مرحله‌ی {["", "۱", "۲", "۳"][index]} از ۳</span>
        <button onClick={onSkip} className="font-semibold underline-offset-4 hover:underline">بعداً</button>
      </div>

      {current === "name" && (
        <form className="grid gap-4" onSubmit={(e) => { e.preventDefault(); update.mutate(name, { onSuccess: () => setStep("circle") }); }}>
          <h2 className="display text-3xl font-extrabold">خوش آمدی! اسمت چیست؟</h2>
          <Field label="دوستانت تو را با چه اسمی ببینند؟" value={name} onChange={(e) => setName(e.target.value)} maxLength={60} autoFocus error={update.error?.message} />
          <Button type="submit" size="lg" loading={update.isPending} disabled={!name.trim()}>ادامه</Button>
        </form>
      )}

      {current === "circle" && (
        <form className="grid gap-4" onSubmit={(e) => { e.preventDefault(); create.mutate(circleName, { onSuccess: (c) => { setCircleId(c.id); setStep("first"); } }); }}>
          <div>
            <h2 className="display text-3xl font-extrabold">حلقه‌ی اولت را بساز</h2>
            <p className="mt-1 text-sm text-ink-soft">حلقه یعنی گروهی که کیف پول مشترک دارند: هم‌خانه‌ای‌ها، همسفرها، خانواده.</p>
          </div>
          <Field label="اسم حلقه" placeholder="مثلاً خانه‌ی ولیعصر" value={circleName} onChange={(e) => setCircleName(e.target.value)} maxLength={60} autoFocus error={create.error?.message} />
          <div className="flex flex-wrap gap-2" role="group" aria-label="پیشنهاد اسم">
            {IDEAS.map((i) => (
              <button type="button" key={i} onClick={() => setCircleName(i)} className="rounded-full border border-white/70 bg-white/60 px-3.5 py-1.5 text-sm transition active:scale-95">{i}</button>
            ))}
          </div>
          <Button type="submit" size="lg" loading={create.isPending} disabled={!circleName.trim()}>بساز و ادامه</Button>
          <p className="text-center text-xs text-ink-soft">دوستی تو را دعوت کرده؟ لینک دعوتش را باز کن؛ لازم نیست حلقه‌ی جدید بسازی.</p>
        </form>
      )}

      {current === "first" && (
        <div className="grid gap-4">
          <div>
            <h2 className="display text-3xl font-extrabold">از کجا شروع کنیم؟</h2>
            <p className="mt-1 text-sm text-ink-soft">بعداً می‌توانی بقیه را هم باز کنی؛ همه به همین حلقه وصل‌اند.</p>
          </div>
          <ul className="grid gap-2.5">
            {FIRST.map((f) => (
              <li key={f.tab}>
                <button onClick={() => router.push(`/circles/${circleId}?tab=${f.tab}`)} className="glass flex w-full items-center gap-3 rounded-3xl p-4 text-start transition active:scale-[0.99]">
                  <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-ink text-coral"><Icon name={f.icon} /></span>
                  <span className="flex-1"><span className="block font-bold">{f.title}</span><span className="text-xs text-ink-soft">{f.hint}</span></span>
                </button>
              </li>
            ))}
          </ul>
          <Button variant="ghost" onClick={() => router.push(`/circles/${circleId}`)}>فعلاً فقط حلقه را ببینم</Button>
        </div>
      )}
    </section>
  );
}
