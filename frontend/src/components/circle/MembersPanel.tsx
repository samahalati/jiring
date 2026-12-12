"use client";
import { useState } from "react";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { type Member, useAddGuest, useCreateInvite } from "@/lib/api/hooks";

export function MembersPanel({ circleId, members }: { circleId: string; members: Member[] }) {
  const addGuest = useAddGuest(circleId);
  const invite = useCreateInvite(circleId);
  const [guest, setGuest] = useState("");
  const [copied, setCopied] = useState(false);
  const owner = members.find((m) => m.is_me)?.role === "owner";
  const link = invite.data ? `${window.location.origin}/join/${invite.data.token}` : null;

  async function share() {
    if (!link) return;
    if (navigator.share) await navigator.share({ title: "دعوت به جیرینگ", url: link }).catch(() => undefined);
    else await navigator.clipboard.writeText(link);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <section className="grid gap-6">
      <ul className="grid gap-2">
        {members.map((m) => (
          <li key={m.id} className="glass flex items-center gap-3 rounded-2xl px-4 py-3">
            <Avatar name={m.display_name} /> <span className="flex-1 font-medium">{m.display_name}{m.is_me && " (من)"}</span>
            {m.role === "owner" && <span className="rounded-full bg-ink px-2.5 py-0.5 text-xs text-white">مدیر</span>}
            {m.is_guest && <span className="rounded-full bg-white/70 px-2.5 py-0.5 text-xs">مهمان</span>}
          </li>
        ))}
      </ul>

      <form className="glass grid gap-3 rounded-3xl p-5" onSubmit={(e) => { e.preventDefault(); addGuest.mutate(guest, { onSuccess: () => setGuest("") }); }}>
        <h2 className="display text-lg font-bold">افزودن مهمان</h2>
        <p className="text-sm text-ink-soft">کسی که هنوز ثبت‌نام نکرده را فقط با اسم اضافه کن؛ بعداً می‌تواند سهمش را «ادعا» کند.</p>
        <div className="flex gap-2"><Field label="نام" className="flex-1" value={guest} onChange={(e) => setGuest(e.target.value)} error={addGuest.error?.message} /><Button type="submit" className="self-end" loading={addGuest.isPending} disabled={!guest.trim()}>افزودن</Button></div>
      </form>

      {owner && (
        <div className="glass grid gap-3 rounded-3xl p-5">
          <h2 className="display text-lg font-bold">لینک دعوت</h2>
          {link ? (
            <div className="grid gap-2"><code dir="ltr" className="truncate rounded-xl bg-white/70 px-3 py-2 text-xs">{link}</code><Button onClick={share}><Icon name={copied ? "check" : "link"} size={18} /> {copied ? "کپی شد" : "اشتراک‌گذاری"}</Button></div>
          ) : (
            <Button variant="glass" loading={invite.isPending} onClick={() => invite.mutate()}><Icon name="link" size={18} /> ساخت لینک (۷ روزه)</Button>
          )}
        </div>
      )}
    </section>
  );
}
