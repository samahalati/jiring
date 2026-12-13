"use client";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { Empty } from "@/components/ui/Empty";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon } from "@/components/ui/Icon";
import {
  type Member, type Settlement, useBalances, usePayOnline, usePlan, useRecordSettlement, useSettlementAction, useSettlements,
} from "@/lib/api/hooks";
import { formatToman } from "@/lib/money";

export function BalancesPanel({ circleId, members }: { circleId: string; members: Member[] }) {
  const balances = useBalances(circleId);
  const plan = usePlan(circleId);
  const settlements = useSettlements(circleId);
  const record = useRecordSettlement(circleId);
  const pay = usePayOnline(circleId);
  const confirm = useSettlementAction(circleId, "confirm");
  const reject = useSettlementAction(circleId, "reject");
  const me = members.find((m) => m.is_me);
  const name = (id: string) => members.find((m) => m.id === id)?.display_name ?? "؟";
  const mine = balances.data?.find((b) => b.member === me?.id)?.balance ?? 0;
  const pending = settlements.data?.results.filter((s) => s.status === "pending") ?? [];

  async function payOnline(t: { sender: string; receiver: string; amount: number }) {
    const s = await record.mutateAsync({ ...t, method: "gateway" });
    const { payment_url } = await pay.mutateAsync(s.id);
    window.location.assign(payment_url);
  }

  if (balances.isLoading) return <div className="grid place-items-center py-12"><Dots /></div>;
  if (balances.error && !balances.data) return <ErrorState message={balances.error.message} onRetry={() => balances.refetch()} />;
  return (
    <section className="grid gap-6">
      <div className="note note-quiet grid gap-1 rounded-3xl p-6 text-center">
        <p className="relative z-10 text-sm font-bold text-white/70">وضعیت من</p>
        <p className={`display relative z-10 text-3xl ${mine < 0 ? "text-(--note-bad)" : mine > 0 ? "text-(--note-good)" : ""}`}>{mine === 0 ? "تسویه‌ای" : formatToman(mine)}</p>
        <p className="relative z-10 text-sm text-white/80">{mine > 0 ? "از بقیه طلب داری" : mine < 0 ? "به بقیه بدهکاری" : "هیچ بدهی یا طلبی نداری"}</p>
      </div>

      <div className="grid gap-2">
        <h2 className="display text-lg">تراز اعضا <span className="text-sm font-normal text-ink-soft">(مثبت: طلب دارد، منفی: بدهکار است)</span></h2>
        <ul className="grid gap-2">
          {balances.data?.map((b) => (
            <li key={b.member} className="surface flex flex-wrap items-center gap-x-3 gap-y-1 rounded-2xl px-4 py-3">
              <Avatar name={b.display_name} /> <span className="font-medium">{b.display_name}</span><span aria-hidden className="leader" />
              <span className={`font-bold tabular-nums ${b.balance < 0 ? "text-bad" : b.balance > 0 ? "text-mint" : "text-ink-soft"}`}>{formatToman(b.balance, { sign: true })}</span>
            </li>
          ))}
        </ul>
      </div>

      {pending.length > 0 && (
        <div className="grid gap-2">
          <h2 className="display text-lg">منتظر تأیید</h2>
          {pending.map((s: Settlement) => (
            <div key={s.id} className="surface flex flex-wrap items-center gap-3 rounded-2xl px-4 py-3">
              <span className="flex-1 text-sm">{name(s.sender)} ← {name(s.receiver)} · <b>{formatToman(s.amount)}</b></span>
              {s.receiver === me?.id && <Button size="sm" loading={confirm.isPending} onClick={() => confirm.mutate(s.id)}><Icon name="check" size={16} /> دریافت شد</Button>}
              {(s.receiver === me?.id || s.sender === me?.id) && <Button size="sm" variant="ghost" onClick={() => reject.mutate(s.id)}>رد</Button>}
              {s.sender === me?.id && <Button size="sm" variant="surface" loading={pay.isPending} onClick={() => pay.mutateAsync(s.id).then((r) => window.location.assign(r.payment_url))}><Icon name="card" size={16} /> پرداخت آنلاین</Button>}
            </div>
          ))}
        </div>
      )}

      <div className="grid gap-2">
        <h2 className="display text-lg">پیشنهاد تسویه <span className="text-sm font-normal text-ink-soft">(کم‌ترین تعداد پرداخت)</span></h2>
        {!plan.data?.length ? (
          <Empty title="همه‌چیز تسویه است" hint="هیچ‌کس به دیگری بدهکار نیست." />
        ) : (
          plan.data.map((t) => (
            <div key={`${t.sender}-${t.receiver}`} className="surface animate-rise grid gap-3 rounded-3xl p-4">
              <p className="flex items-center gap-2 font-semibold"><Icon name="swap" size={18} className="text-brand-deep" /> {name(t.sender)} باید به {name(t.receiver)} بدهد <b className="ms-auto tabular-nums">{formatToman(t.amount)}</b></p>
              {(t.sender === me?.id || t.receiver === me?.id) && (
                <div className="flex flex-wrap gap-2">
                  {t.sender === me?.id && <Button size="sm" loading={record.isPending || pay.isPending} onClick={() => payOnline(t)}><Icon name="card" size={16} /> پرداخت آنلاین</Button>}
                  <Button size="sm" variant="surface" loading={record.isPending} onClick={() => record.mutate({ ...t, method: "cash" })}>
                    {t.sender === me?.id ? "نقدی پرداختم" : "نقدی دریافت کردم"}
                  </Button>
                </div>
              )}
            </div>
          ))
        )}
      </div>
      {(record.error || pay.error) && <p role="alert" className="text-sm text-bad">{(record.error ?? pay.error)?.message}</p>}
    </section>
  );
}
