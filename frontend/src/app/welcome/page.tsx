import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/Logo";
import { Icon, type IconName } from "@/components/ui/Icon";

export const metadata: Metadata = {
  title: "یه حلقه، یه کیف پول مشترک",
  description: "دنگ دوستانه، برنامه‌ی سفر و آشپزی خانواده: همه در یک حلقه، با تومان و تاریخ شمسی.",
};

const cta = "inline-flex h-14 items-center justify-center gap-2 rounded-full bg-coral px-8 text-lg font-semibold text-ink shadow-[0_8px_24px_-8px_rgb(255_79_112/0.7)] transition active:scale-[0.96] hover:bg-coral-deep hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink";

const SCENARIOS: { icon: IconName; name: string; quote: string; points: string[] }[] = [
  { icon: "wallet", name: "دنگی", quote: "«ویلا را من حساب کردم؛ چه کسی چقدر بدهکار است؟»", points: ["تقسیم مساوی، سهمی، درصدی یا مبلغ دقیق", "کمترین تعداد انتقال برای تسویه", "پرداخت با زرین‌پال و خروجی اکسل"] },
  { icon: "trip", name: "سفر", quote: "«چهار نفریم؛ هر وقت بخواهیم می‌رویم. برنامه و بودجه چه می‌شود؟»", points: ["برنامه‌ی روز‌به‌روز، لیست وسایل و نظرسنجی", "رزرو ویلا و ماشین که مستقیم دنگ می‌شود", "بودجه در برابر خرج واقعی، تقویم و نقشه"] },
  { icon: "pot", name: "آشپزی", quote: "«این‌ها را در خانه دارم؛ چه بپزم؟»", points: ["مواد خانه را بزن، پیشنهاد غذا بگیر", "غذاهای نزدیک به انقضا اولویت دارند", "هزینه‌ی هر غذا با قیمت امروز، لیست خرید هوشمند"] },
];

const STEPS = [
  ["۱", "شماره‌ات را بزن", "بدون رمز عبور؛ یک کد پیامکی کافی است."],
  ["۲", "حلقه بساز و دعوت کن", "خانه، سفر یا دورهمی. با یک لینک دوستانت را بیاور."],
  ["۳", "از هر بخش شروع کن", "همه‌ی بخش‌ها به یک کیف پول مشترک وصل‌اند؛ هیچ عددی را دوباره نمی‌نویسی."],
] as const;

export default function Welcome() {
  return (
    <main className="mx-auto grid max-w-4xl gap-16 px-5 pb-20 pt-8 sm:px-8">
      <header className="flex items-center justify-between">
        <div className="w-28 text-ink"><Logo still /></div>
        <Link href="/login" className="glass inline-flex h-11 items-center rounded-full px-5 text-sm font-semibold transition active:scale-95">ورود</Link>
      </header>

      <section className="grid gap-6 pt-6 text-center sm:pt-12">
        <h1 className="display reveal text-balance text-5xl font-extrabold leading-tight sm:text-6xl">یه حلقه، یه کیف پول مشترک</h1>
        <p className="mx-auto max-w-xl text-pretty text-lg text-ink-soft">
          دنگ دوستانه، برنامه‌ی سفر و آشپزی خانواده؛ همه در یک جا، با تومان و تاریخ شمسی. بدون جدول‌های اکسل و پیام‌های گروه.
        </p>
        <div className="flex flex-wrap items-center justify-center gap-3">
          <Link href="/login" className={cta}>با شماره‌ی موبایل شروع کن <Icon name="back" size={20} className="rotate-180" /></Link>
          <a href="#how" className="glass inline-flex h-14 items-center rounded-full px-6 font-semibold transition active:scale-95">چطور کار می‌کند؟</a>
        </div>
      </section>

      <section aria-labelledby="scenarios" className="grid gap-5">
        <h2 id="scenarios" className="display text-3xl font-extrabold">یک حلقه، سه کار روزمره</h2>
        <ul className="grid gap-4 md:grid-cols-3">
          {SCENARIOS.map((s) => (
            <li key={s.name} className="glass grid content-start gap-3 rounded-3xl p-5">
              <span className="grid size-12 place-items-center rounded-2xl bg-ink text-coral"><Icon name={s.icon} /></span>
              <h3 className="display text-2xl font-bold">{s.name}</h3>
              <p className="text-sm font-medium text-ink-soft">{s.quote}</p>
              <ul className="grid gap-1.5 text-sm">
                {s.points.map((p) => (
                  <li key={p} className="flex gap-2"><Icon name="check" size={16} className="mt-0.5 shrink-0 text-mint" />{p}</li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      </section>

      <section id="how" aria-labelledby="how-h" className="grid gap-5 scroll-mt-6">
        <h2 id="how-h" className="display text-3xl font-extrabold">چطور شروع کنم؟</h2>
        <ol className="grid gap-4 md:grid-cols-3">
          {STEPS.map(([n, t, d]) => (
            <li key={n} className="glass flex gap-4 rounded-3xl p-5">
              <span className="display grid size-11 shrink-0 place-items-center rounded-full bg-coral text-xl font-extrabold">{n}</span>
              <span><span className="block font-bold">{t}</span><span className="text-sm text-ink-soft">{d}</span></span>
            </li>
          ))}
        </ol>
      </section>

      <section aria-label="چرا جیرینگ" className="grid gap-3 sm:grid-cols-3">
        {[["users", "نقش‌ها", "مدیر، عضو و ناظر: هر کس فقط کار خودش را می‌کند."], ["coins", "تومان و شمسی", "همه‌چیز فارسی، راست‌به‌چپ و با رقم‌های فارسی."], ["check", "بدون دوباره‌کاری", "خرید آشپزی یا رزرو سفر، خودش در دفتر دنگ ثبت می‌شود."]].map(([i, t, d]) => (
          <div key={t} className="glass flex items-start gap-3 rounded-3xl p-4">
            <Icon name={i as IconName} className="mt-0.5 shrink-0 text-coral-deep" />
            <p className="text-sm"><b>{t}.</b> {d}</p>
          </div>
        ))}
      </section>

      <section className="glass grid justify-items-center gap-4 rounded-[2rem] p-8 text-center">
        <h2 className="display text-3xl font-extrabold">آماده‌ای؟</h2>
        <p className="text-ink-soft">کمتر از یک دقیقه طول می‌کشد.</p>
        <Link href="/login" className={cta}>شروع کن</Link>
      </section>

      <footer className="text-center text-xs text-ink-soft">
        جیرینگ · پروژه‌ی متن‌باز با Django، Celery، Redis و Next.js ·{" "}
        <a className="underline underline-offset-4" href="https://github.com/samahalati/jiring" rel="noopener noreferrer">کد روی گیت‌هاب</a>
      </footer>
    </main>
  );
}
