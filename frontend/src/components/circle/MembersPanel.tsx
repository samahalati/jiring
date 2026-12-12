"use client";
import { useState } from "react";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";
import { type Member, useAddGuest, useChangeRole, useCreateInvite } from "@/lib/api/hooks";
import { can, ROLE_LABEL } from "@/lib/rbac";

export function MembersPanel({ circleId, members }: { circleId: string; members: Member[] }) {
  const addGuest = useAddGuest(circleId);
  const invite = useCreateInvite(circleId);
  const [guest, setGuest] = useState("");
  const [copied, setCopied] = useState(false);
  const changeRole = useChangeRole(circleId);
  const role = members.find((m) => m.is_me)?.role;
  const isOwner = role === "owner";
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
            {isOwner && !m.is_me && !m.is_guest ? (
              <select aria-label={`نقش ${m.display_name}`} value={m.role} onChange={(e) => changeRole.mutate({ member_id: m.id, role: e.target.value as NonNullable<Member["role"]> })} className="h-9 rounded-full border border-white/70 bg-white/70 px-3 text-xs font-semibold">
                {Object.entries(ROLE_LABEL).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
              </select>
            ) : (
              <span className={`rounded-full px-2.5 py-0.5 text-xs ${m.role === "owner" || m.role === "admin" ? "bg-ink text-white" : "bg-white/70"}`}>{ROLE_LABEL[m.role ?? "member"]}</span>
            )}
            {m.is_guest && <span className="rounded-full bg-white/70 px-2.5 py-0.5 text-xs">مهمان</span>}
          </li>
        ))}
      </ul>

      {changeRole.error && <p role="alert" className="text-sm text-coral-deep">{changeRole.error.message}</p>}
      {can(role, "member") && <form className="glass grid gap-3 rounded-3xl p-5" onSubmit={(e) => { e.preventDefault(); if (guest.trim()) addGuest.mutate(guest, { onSuccess: () => setGuest("") }); }}>
        <h2 className="display text-lg font-bold">افزودن مهمان</h2>
        <p className="text-sm text-ink-soft">کسی که هنوز ثبت‌نام نکرده را فقط با اسم اضافه کن؛ بعداً می‌تواند سهمش را «ادعا» کند.</p>
        <div className="flex gap-2"><Field label="نام" className="flex-1" value={guest} onChange={(e) => setGuest(e.target.value)} error={addGuest.error?.message} /><Button type="submit" className="self-end" loading={addGuest.isPending}>افزودن</Button></div>
      </form>}

      {can(role, "admin") && (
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
