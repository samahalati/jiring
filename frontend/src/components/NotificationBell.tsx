"use client";
import Link from "next/link";
import { useState } from "react";
import { useMarkNotificationsRead, useNotifications } from "@/lib/api/hooks";
import { jalaliShort } from "@/lib/jalali";
import { faNum } from "@/lib/money";
import { PushToggle } from "./pwa/PushToggle";
import { Icon } from "./ui/Icon";

/** Notifications carry ids, not URLs; the client decides where they lead. */
function target(data: unknown): string | null {
  const d = (data ?? {}) as { circle_id?: string; trip_id?: string };
  if (!d.circle_id) return null;
  return d.trip_id ? `/circles/${d.circle_id}/trips/${d.trip_id}` : `/circles/${d.circle_id}`;
}

export function NotificationBell() {
  const [open, setOpen] = useState(false);
  const { data } = useNotifications();
  const markRead = useMarkNotificationsRead();
  const items = data?.results ?? [];
  const unread = items.filter((n) => !n.read_at).length;
  return (
    <div className="relative">
      <button
        aria-label={`اعلان‌ها${unread ? ` (${faNum(unread)} خوانده‌نشده)` : ""}`}
        onClick={() => { setOpen((o) => !o); if (!open && unread) markRead.mutate(); }}
        className="relative grid size-10 place-items-center rounded-xl text-ink-soft transition hover:bg-sunken hover:text-ink"
      >
        <Icon name="bell" />
        {unread > 0 && <span className="animate-pop absolute -end-0.5 -top-0.5 grid min-w-5 place-items-center rounded-full bg-rose text-ink px-1 text-[11px] font-bold">{faNum(unread)}</span>}
      </button>
      {open && (
        <div className="surface animate-pop absolute end-0 top-12 z-50 w-80 max-w-[85vw] origin-top-left rounded-2xl p-2 shadow-xl">
          {items.length === 0 ? (
            <p className="p-6 text-center text-sm text-ink-soft">اعلانی نیست</p>
          ) : (
            <ul className="max-h-96 overflow-y-auto">
              {items.map((n) => {
                const href = target(n.data);
                const body = (
                  <>
                    <p className="text-sm font-semibold">{n.title}</p>
                    <p className="flex justify-between text-xs text-ink-soft"><span>{n.body}</span><span>{jalaliShort(n.created_at)}</span></p>
                  </>
                );
                return (
                  <li key={n.id}>
                    {href ? <Link href={href} onClick={() => setOpen(false)} className="block rounded-2xl px-3 py-2.5 hover:bg-sunken">{body}</Link> : <div className="px-3 py-2.5">{body}</div>}
                  </li>
                );
              })}
            </ul>
          )}
          <PushToggle />
        </div>
      )}
    </div>
  );
}
