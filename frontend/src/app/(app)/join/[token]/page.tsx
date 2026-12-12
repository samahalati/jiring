"use client";
import { useParams, useRouter } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { useJoin } from "@/lib/api/hooks";

export default function JoinPage() {
  const { token } = useParams<{ token: string }>();
  const router = useRouter();
  const join = useJoin();
  return (
    <main className="glass animate-pop mx-auto mt-16 grid max-w-md gap-5 rounded-[2rem] p-8 text-center">
      <span className="mx-auto grid size-16 place-items-center rounded-3xl bg-ink text-coral"><Icon name="link" size={28} /></span>
      <h1 className="display text-3xl font-extrabold">به یک حلقه دعوت شده‌ای</h1>
      <p className="text-ink-soft">با پیوستن، هزینه‌ها و تراز حساب این حلقه را می‌بینی.</p>
      {join.error && <p className="text-sm text-coral-deep" role="alert">{join.error.message}</p>}
      <Button size="lg" loading={join.isPending} onClick={() => join.mutate(token, { onSuccess: (m) => router.replace("/") })}>
        پیوستن به حلقه
      </Button>
    </main>
  );
}
