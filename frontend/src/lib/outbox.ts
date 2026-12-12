/** Offline write queue, as pure logic over an injected storage + sender (so it is unit-tested without a browser).
 *
 * Only append-only, idempotent writes belong here: add / edit / delete of an expense. Each item
 * carries the `Idempotency-Key` it was given *when created*, so a retry after "the request reached
 * the server but the reply was lost" is a no-op on the server instead of a duplicate. Edits and
 * deletes name the expense they were based on; if somebody changed it meanwhile the server answers
 * "stale" and the item becomes a *conflict* the user resolves, never a silent overwrite. */

export type Kind = "add" | "edit" | "void";


export interface QueuedItem {
  id: string; // = Idempotency-Key
  userId: string; // only the account that queued it may send it
  circleId: string;
  body: unknown;
  createdAt: number;
  kind?: Kind; // missing = "add" (items stored before edit/delete existed)
  target?: string; // the expense an edit / delete is based on
  error?: string; // set when the server rejected it for good (4xx): stays visible until resolved
  /** The expense was changed by someone else first. `current` = what it became (null = deleted). */
  conflict?: { current: string | null };
}

export type SendResult =
  | { kind: "ok" }
  | { kind: "retry" }
  | { kind: "reject"; message: string }
  | { kind: "conflict"; message: string; current: string | null };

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
    /** A newer change to the same expense replaces a still-waiting older one (edit-then-delete must
     * not conflict with itself). Resolved conflicts re-enter through here as well. */
    enqueue(item: Omit<QueuedItem, "createdAt" | "error" | "conflict">): QueuedItem {
      const full = { ...item, createdAt: Date.now() };
      const keep = read().filter((i) => !(item.target && i.target === item.target && i.userId === item.userId && !i.error));
      write([...keep, full]);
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
    async flush(userId: string): Promise<{ synced: number; refused: number; blocked: boolean }> {
      if (flushing) return { synced: 0, refused: 0, blocked: false };
      flushing = true;
      let synced = 0;
      let refused = 0;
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
            const mark = res.kind === "conflict" ? { error: res.message, conflict: { current: res.current } } : { error: res.message };
            write(read().map((i) => (i.id === item.id ? { ...i, ...mark } : i)));
            refused++;
          }
        }
      } finally {
        flushing = false;
      }
      return { synced, refused, blocked };
    },
  };
}

export type Outbox = ReturnType<typeof createOutbox>;
