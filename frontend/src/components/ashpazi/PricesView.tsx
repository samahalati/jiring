"use client";
import { useState } from "react";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { useIngredients } from "@/lib/api/hooks";
import { packLabel, trend, type Unit } from "@/lib/ashpazi";
import { faNum, formatToman } from "@/lib/money";

export function PricesView() {
  const { data, isLoading, error, refetch } = useIngredients();
  const [q, setQ] = useState("");
  if (isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (error) return <ErrorState message={error.message} onRetry={() => refetch()} />;
  const rows = (data ?? []).filter((i) => i.name.includes(q.trim()));
  return (
    <section className="grid gap-3">
      <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="جستجوی ماده" aria-label="جستجوی ماده" className="surface h-11 rounded-full px-5 outline-none focus:border-ink focus:ring-4 focus:ring-ink/10" />
      {!rows.length ? <Empty title="ماده‌ای پیدا نشد" /> : (
        <ul className="grid gap-2">
          {rows.map((i) => {
            const t = trend(i.price, i.price_30d);
            return (
              <li key={i.id} className="surface flex items-center justify-between gap-3 rounded-2xl px-4 py-3">
                <div><p className="font-semibold">{i.name}</p><p className="text-xs text-ink-soft">{packLabel(i.unit as Unit)}</p></div>
                <div className="text-end">
                  <p className="font-bold tabular-nums">{i.price == null ? "—" : formatToman(i.price)}</p>
                  {t != null && t !== 0 && <p className={`text-xs font-bold ${t > 0 ? "text-coral-deep" : "text-mint"}`}>{t > 0 ? "▲" : "▼"} {faNum(Math.abs(t))}٪ نسبت به ماه قبل</p>}
                </div>
              </li>
            );
          })}
        </ul>
      )}
      <p className="text-center text-xs text-ink-soft">قیمت‌ها از منبع قیمت پروژه می‌آید و ممکن است با بازار تفاوت داشته باشد.</p>
    </section>
  );
}
