"use client";
import { useMemo, useSyncExternalStore } from "react";
import { ApiError } from "./api/client";
import { createOutbox, type Kind, type QueuedItem, type SendResult } from "./outbox";
import { persister } from "./persist";

const OUTBOX_KEY = "jiring-outbox:v1";

type Envelope = { error?: { code?: string; message?: string; details?: { replaced_by?: string | null } | null } };
const expensesUrl = (circleId: string, target?: string) => `/api/v1/circles/${circleId}/expenses/${target ? `${target}/` : ""}`;
const METHOD = { add: "POST", edit: "PATCH", void: "DELETE" } as const;

/** One request, classified. A thrown fetch (no network) and 5xx/429/408/401/transient-409 are
 * *transient*: keep the item. "expense_stale" is a conflict for the user to resolve. Any other 4xx is
 * the server saying "no" for good: surface it, don't retry forever. */
async function call(kind: Kind, circleId: string, target: string | undefined, body: unknown, key: string): Promise<SendResult & { data?: unknown }> {
  let res: Response;
  try {
    res = await fetch(expensesUrl(circleId, target), {
      method: METHOD[kind],
      headers: { "content-type": "application/json", "idempotency-key": key },
      body: kind === "void" ? undefined : JSON.stringify(body),
    });
  } catch {
    return { kind: "retry" };
  }
  if (res.ok) return { kind: "ok", data: await res.json().catch(() => undefined) };
  const env = (await res.json().catch(() => ({}))) as Envelope;
  if (res.status === 409 && env.error?.code === "expense_stale") {
    return { kind: "conflict", message: env.error.message ?? "این هزینه در این فاصله تغییر کرده است", current: env.error.details?.replaced_by ?? null };
  }
  if (res.status >= 500 || [401, 408, 409, 429].includes(res.status)) return { kind: "retry" };
  return { kind: "reject", message: env.error?.message ?? "سرور این تغییر را نپذیرفت" };
}

const storage = typeof window === "undefined" ? { getItem: () => null, setItem: () => undefined, removeItem: () => undefined } : window.localStorage;
export const outbox = createOutbox({ storage, key: OUTBOX_KEY, send: (i) => call(i.kind ?? "add", i.circleId, i.target, i.body, i.id) });

if (typeof window !== "undefined") window.addEventListener("storage", (e) => e.key === OUTBOX_KEY && outbox.invalidate()); // another tab changed it

/** Send what the signed-in user has queued. Across tabs, a Web Lock keeps it to one flusher (the
 * idempotency key makes a double send harmless anyway; the lock just avoids the wasted work). */
export async function flushOutbox(user: string): Promise<number> {
  if (!user || !outbox.list().length) return 0;
  const run = () => outbox.flush(user).then((r) => r.synced + r.refused); // either way the server state moved on: refresh
  return typeof navigator !== "undefined" && navigator.locks ? ((await navigator.locks.request("jiring-outbox-flush", { ifAvailable: true }, (lock) => (lock ? run() : 0))) ?? 0) : run();
}

/** Do a change now, or queue it if there is no connection. The key is fixed up front: if the request
 * reached the server but the reply was lost, the later retry is a no-op there. Online conflicts and
 * rejections throw (the caller shows them); offline ones surface later on the queued item. */
export async function submitChange(kind: Kind, circleId: string, body: unknown, userId: string, target?: string): Promise<{ queued: boolean; data?: unknown }> {
  const id = crypto.randomUUID();
  const queue = () => (outbox.enqueue({ id, userId, circleId, body, kind, target }), { queued: true });
  if (typeof navigator !== "undefined" && !navigator.onLine) return queue();
  const res = await call(kind, circleId, target, body, id);
  if (res.kind === "ok") return { queued: false, data: res.data };
  if (res.kind === "retry") return queue();
  throw new ApiError(res.message, res.kind === "conflict" ? "expense_stale" : "rejected", res.kind === "conflict" ? 409 : 422);
}
export const submitExpense = (circleId: string, body: unknown, userId: string) => submitChange("add", circleId, body, userId);

/** "Apply my change to the new version" / "delete the new version too": requeue with a new target. */
export function retargetConflict(item: QueuedItem, target: string): void {
  outbox.discard(item.id);
  outbox.enqueue({ id: crypto.randomUUID(), userId: item.userId, circleId: item.circleId, body: item.body, kind: item.kind, target });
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
