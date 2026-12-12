/** Offline write queue, as pure logic over an injected storage + sender (so it is unit-tested without a browser).
 *
 * Only append-only, idempotent writes belong here. Each item carries the `Idempotency-Key` it was
 * given *when created*, so a retry after "the request reached the server but the reply was lost"
 * is a no-op on the server instead of a duplicate. */

export interface QueuedItem {
  id: string; // = Idempotency-Key
  userId: string; // only the account that queued it may send it
  circleId: string;
  body: unknown;
  createdAt: number;
  error?: string; // set when the server rejected it for good (4xx): stays visible until discarded
}

export type SendResult = { kind: "ok" } | { kind: "retry" } | { kind: "reject"; message: string };

export interface OutboxOptions {
  storage: Pick<Storage, "getItem" | "setItem" | "removeItem">;
  send: (item: QueuedItem) => Promise<SendResult>;
  key?: string;
  /** Called after each item the server accepted. */
  onSynced?: (item: QueuedItem) => void;
}

export function createOutbox({ storage, send, onSynced, key = "jiring-outbox:v1" }: OutboxOptions) {
  const listeners = new Set<() => void>();
  let cache: QueuedItem[] | null = null;
  let flushing = false;

  const read = (): QueuedItem[] => {
    if (cache) return cache;
    try {
      const parsed: unknown = JSON.parse(storage.getItem(key) ?? "[]");
      cache = Array.isArray(parsed) ? (parsed as QueuedItem[]) : [];
    } catch {
      cache = []; // corrupt storage must not brick the app
    }
    return cache;
  };
  const write = (items: QueuedItem[]) => {
    cache = items;
    if (items.length) storage.setItem(key, JSON.stringify(items));
    else storage.removeItem(key);
    listeners.forEach((l) => l());
  };

  return {
    /** Stable reference between changes (safe for useSyncExternalStore). */
    list: read,
    enqueue(item: Omit<QueuedItem, "createdAt" | "error">): QueuedItem {
      const full = { ...item, createdAt: Date.now() };
      write([...read(), full]);
      return full;
    },
    discard: (id: string) => write(read().filter((i) => i.id !== id)),
    clear: () => write([]),
    /** Another tab changed storage: drop our cache and tell the UI. */
    invalidate() {
      cache = null;
      listeners.forEach((l) => l());
    },
    subscribe(l: () => void) {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    /** Send what this user queued, oldest first. Stops at the first transient failure (order matters
     * little for expenses, but hammering a dead network does). Never runs twice concurrently. */
    async flush(userId: string): Promise<{ synced: number; blocked: boolean }> {
      if (flushing) return { synced: 0, blocked: false };
      flushing = true;
      let synced = 0;
      let blocked = false;
      try {
        for (const item of read().filter((i) => i.userId === userId && !i.error)) {
          const res = await send(item);
          if (res.kind === "retry") {
            blocked = true;
            break;
          }
          if (res.kind === "ok") {
            write(read().filter((i) => i.id !== item.id));
            synced++;
            onSynced?.(item);
          } else {
            write(read().map((i) => (i.id === item.id ? { ...i, error: res.message } : i)));
          }
        }
      } finally {
        flushing = false;
      }
      return { synced, blocked };
    },
  };
}

export type Outbox = ReturnType<typeof createOutbox>;
