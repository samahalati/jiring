"use client";
import { useState } from "react";
import { useMarkNotificationsRead, useNotifications } from "@/lib/api/hooks";
import { jalaliShort } from "@/lib/jalali";
import { Icon } from "./ui/Icon";

export function NotificationBell() {
  const [open, setOpen] = useState(false);
  const { data } = useNotifications();
  const markRead = useMarkNotificationsRead();
  const items = data?.results ?? [];
  const unread = items.filter((n) => !n.read_at).length;
  return (
    <div className="relative">
      <button
        aria-label={`اعلان‌ها${unread ? ` (${unread} خوانده‌نشده)` : ""}`}
        onClick={() => { setOpen((o) => !o); if (!open && unread) markRead.mutate(); }}
        className="glass relative grid size-11 place-items-center rounded-full transition active:scale-90"
      >
        <Icon name="bell" />
        {unread > 0 && <span className="animate-pop absolute -end-0.5 -top-0.5 grid min-w-5 place-items-center rounded-full bg-coral px-1 text-[11px] font-bold">{unread}</span>}
      </button>
      {open && (
        <div className="glass animate-pop absolute end-0 top-14 z-40 w-80 max-w-[85vw] origin-top-right rounded-3xl p-2">
          {items.length === 0 ? (
            <p className="p-6 text-center text-sm text-ink-soft">اعلانی نیست</p>
          ) : (
            <ul className="max-h-96 overflow-y-auto">
              {items.map((n) => (
                <li key={n.id} className="rounded-2xl px-3 py-2.5 hover:bg-white/60">
                  <p className="text-sm font-semibold">{n.title}</p>
                  <p className="flex justify-between text-xs text-ink-soft"><span>{n.body}</span><span>{jalaliShort(n.created_at)}</span></p>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
