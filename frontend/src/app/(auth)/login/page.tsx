"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Suspense, useEffect, useState } from "react";
import { Logo } from "@/components/Logo";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { api, ApiError, unwrap } from "@/lib/api/client";
import { formatPhone, onlyDigits, toFa } from "@/lib/digits";

function LoginForm() {
  const router = useRouter();
  const qc = useQueryClient();
  const next = useSearchParams().get("next") ?? "/";
  const [step, setStep] = useState<"phone" | "code">("phone");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [wait, setWait] = useState(0); // seconds until a new code may be requested
  useEffect(() => { if (wait <= 0) return; const t = setTimeout(() => setWait((w) => w - 1), 1000); return () => clearTimeout(t); }, [wait]);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "ارتباط با سرور برقرار نشد");
    } finally {
      setBusy(false);
    }
  }

  const sendCode = () =>
    run(async () => {
      if (phone.length < 11) throw new ApiError("شماره موبایل باید ۱۱ رقم باشد، مثل ۰۹۱۲۳۴۵۶۷۸۹", "phone", 0);
      unwrap(await api.POST("/api/v1/auth/otp/request/", { body: { phone } })); // `phone` is ASCII digits
      setStep("code");
      setCode("");
      setWait(60);
    });

  const verify = (value = code) =>
    run(async () => {
      if (busy) return;
      if (value.length < 6) throw new ApiError("کد ۶ رقمی را کامل وارد کن", "code", 0);
      const res = await fetch("/api/session", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ phone, code: value }) });
      if (!res.ok) throw new ApiError(((await res.json()) as { error?: { message?: string } }).error?.message ?? "کد نادرست است", "otp", res.status);
      qc.clear(); // nothing from a previous account may linger in memory or the persisted cache
      router.replace(next);
      router.refresh();
    });

  return (
    <main className="mx-auto grid min-h-dvh w-full max-w-md grid-cols-[minmax(0,1fr)] content-start">
      <div className="note note-wide grid justify-items-start gap-3 rounded-b-3xl px-6 pb-44 pt-12">
        <div className="relative z-10 w-60 text-white sm:w-64">
          <Logo />
        </div>
        <p className="relative z-10 max-w-64 text-sm text-white/80">دنگ و دفتر دوستانه: هزینه‌ها، تسویه و سفر در یک حلقه</p>
      </div>
      <form
        className="surface relative z-10 mx-4 -mt-8 grid gap-5 rounded-3xl p-6 shadow-xl shadow-ink/10 sm:p-8"
        onSubmit={(e) => {
          e.preventDefault();
          void (step === "phone" ? sendCode() : verify());
        }}
      >
        <div>
          <h1 className="display text-2xl">{step === "phone" ? "خوش آمدی" : "کد را وارد کن"}</h1>
          <p className="mt-1 text-sm text-ink-soft">
            {step === "phone" ? "شماره موبایلت را بنویس تا کد تأیید برایت پیامک شود." : `کد ۶ رقمی به ${formatPhone(phone)} فرستاده شد.`}
          </p>
        </div>
        {step === "phone" ? (
          <Field label="شماره موبایل" inputMode="numeric" autoComplete="tel-national" dir="ltr" placeholder={toFa("0912 345 6789")} value={formatPhone(phone)} onChange={(e) => setPhone(onlyDigits(e.target.value, 11))} error={error} autoFocus className="[&_input]:text-center [&_input]:text-xl [&_input]:tracking-wider" />
        ) : (
          <Field label="کد تأیید" inputMode="numeric" autoComplete="one-time-code" dir="ltr" className="[&_input]:text-center [&_input]:text-2xl [&_input]:tracking-[0.5em]" value={toFa(code)} onChange={(e) => { const v = onlyDigits(e.target.value, 6); setCode(v); if (v.length === 6) void verify(v); }} error={error} enterKeyHint="done" autoFocus />
        )}
        <Button type="submit" size="lg" loading={busy}>
          {step === "phone" ? "دریافت کد" : "ورود"}
        </Button>
        {step === "code" && (
          <div className="flex items-center justify-between gap-2">
            <Button type="button" variant="ghost" size="sm" disabled={wait > 0 || busy} onClick={() => void sendCode()}>
              {wait > 0 ? `ارسال دوباره تا ${toFa(String(wait))} ثانیه` : "ارسال دوباره‌ی کد"}
            </Button>
            <Button type="button" variant="ghost" size="sm" onClick={() => { setStep("phone"); setCode(""); setError(null); setWait(0); }}>
              ویرایش شماره
            </Button>
          </div>
        )}
      </form>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
