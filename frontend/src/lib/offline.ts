"use client";
import { useMemo, useSyncExternalStore } from "react";
import { ApiError } from "./api/client";
import { createOutbox, type QueuedItem, type SendResult } from "./outbox";
import { persister } from "./persist";

const OUTBOX_KEY = "jiring-outbox:v1";

type Envelope = { error?: { code?: string; message?: string } };
const expensesUrl = (circleId: string) => `/api/v1/circles/${circleId}/expenses/`;

/** One POST, classified. A thrown fetch (no network) and 5xx/429/409/401 are *transient*: keep the item.
 * Any other 4xx is the server saying "no" for good: surface it, don't retry forever. */
async function post(circleId: string, body: unknown, key: string): Promise<SendResult & { data?: unknown }> {
  let res: Response;
  try {
    res = await fetch(expensesUrl(circleId), { method: "POST", headers: { "content-type": "application/json", "idempotency-key": key }, body: JSON.stringify(body) });
  } catch {
    return { kind: "retry" };
  }
  if (res.ok) return { kind: "ok", data: await res.json().catch(() => undefined) };
  if (res.status >= 500 || [401, 408, 409, 429].includes(res.status)) return { kind: "retry" };
  const env = (await res.json().catch(() => ({}))) as Envelope;
  return { kind: "reject", message: env.error?.message ?? "سرور این هزینه را نپذیرفت" };
}

const storage = typeof window === "undefined" ? { getItem: () => null, setItem: () => undefined, removeItem: () => undefined } : window.localStorage;
export const outbox = createOutbox({ storage, key: OUTBOX_KEY, send: (i) => post(i.circleId, i.body, i.id) });

if (typeof window !== "undefined") window.addEventListener("storage", (e) => e.key === OUTBOX_KEY && outbox.invalidate()); // another tab changed it

/** Send what the signed-in user has queued. Across tabs, a Web Lock keeps it to one flusher (the
 * idempotency key makes a double send harmless anyway; the lock just avoids the wasted work). */
export async function flushOutbox(user: string): Promise<number> {
  if (!user || !outbox.list().length) return 0;
  const run = () => outbox.flush(user).then((r) => r.synced);
  return typeof navigator !== "undefined" && navigator.locks ? ((await navigator.locks.request("jiring-outbox-flush", { ifAvailable: true }, (lock) => (lock ? run() : 0))) ?? 0) : run();
}

/** Add an expense now, or queue it if there is no connection. The key is fixed up front: if the request
 * reached the server but the reply was lost, the later retry is a no-op there. */
export async function submitExpense(circleId: string, body: unknown, userId: string): Promise<{ queued: boolean; data?: unknown }> {
  const id = crypto.randomUUID();
  const queue = () => (outbox.enqueue({ id, userId, circleId, body }), { queued: true });
  if (typeof navigator !== "undefined" && !navigator.onLine) return queue();
  const res = await post(circleId, body, id);
  if (res.kind === "ok") return { queued: false, data: res.data };
  if (res.kind === "retry") return queue();
  throw new ApiError(res.message, "rejected", 422);
}

const subscribeOnline = (cb: () => void) => {
  window.addEventListener("online", cb);
  window.addEventListener("offline", cb);
  return () => (window.removeEventListener("online", cb), window.removeEventListener("offline", cb));
};
export const useOnline = () => useSyncExternalStore(subscribeOnline, () => navigator.onLine, () => true);

const EMPTY: QueuedItem[] = [];
/** What is waiting to sync for the signed-in user (optionally one circle). */
export function usePending(userId: string | undefined, circleId?: string): QueuedItem[] {
  const all = useSyncExternalStore(outbox.subscribe, outbox.list, () => EMPTY);
  return useMemo(() => all.filter((i) => i.userId === userId && (!circleId || i.circleId === circleId)), [all, userId, circleId]);
}

/** Everything this device remembers about the account: called on explicit logout (shared phones). */
export async function wipeDeviceData(): Promise<void> {
  outbox.clear();
  await persister.removeClient();
  const reg = await navigator.serviceWorker?.getRegistration();
  reg?.active?.postMessage({ type: "CLEAR" });
}
