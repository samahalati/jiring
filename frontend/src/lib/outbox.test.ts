import { describe, expect, it, vi } from "vitest";
import { createOutbox, type QueuedItem, type SendResult } from "./outbox";

const memory = () => {
  const m = new Map<string, string>();
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k), raw: m };
};
const item = (id: string, userId = "u1") => ({ id, userId, circleId: "c1", body: { description: id } });

function setup(script: (i: QueuedItem) => SendResult | Promise<SendResult> = () => ({ kind: "ok" })) {
  const storage = memory();
  const send = vi.fn(async (i: QueuedItem) => script(i));
  const onSynced = vi.fn();
  return { storage, send, onSynced, box: createOutbox({ storage, send, onSynced }) };
}

describe("outbox", () => {
  it("persists across reloads and keeps the idempotency key it was created with", () => {
    const { storage, box } = setup();
    box.enqueue(item("k1"));
    const again = createOutbox({ storage, send: async () => ({ kind: "ok" }) });
    expect(again.list().map((i) => i.id)).toEqual(["k1"]);
  });

  it("syncs oldest first and removes what the server accepted", async () => {
    const { box, send, onSynced } = setup();
    box.enqueue(item("a"));
    box.enqueue(item("b"));
    expect(await box.flush("u1")).toEqual({ synced: 2, refused: 0, blocked: false });
    expect(send.mock.calls.map(([i]) => i.id)).toEqual(["a", "b"]);
    expect(box.list()).toEqual([]);
    expect(onSynced).toHaveBeenCalledTimes(2);
  });

  it("stops at a transient failure, keeps everything, and retries the same keys next time", async () => {
    let up = false;
    const { box, send } = setup(() => (up ? { kind: "ok" } : { kind: "retry" }));
    box.enqueue(item("a"));
    box.enqueue(item("b"));
    expect(await box.flush("u1")).toEqual({ synced: 0, refused: 0, blocked: true });
    expect(send).toHaveBeenCalledTimes(1); // did not hammer the dead network with item b
    up = true;
    await box.flush("u1");
    expect(send.mock.calls.map(([i]) => i.id)).toEqual(["a", "a", "b"]); // `a` retried with its original key
    expect(box.list()).toEqual([]);
  });

  it("a permanent rejection stays visible with its reason and does not block the others", async () => {
    const { box } = setup((i) => (i.id === "bad" ? { kind: "reject", message: "دیگر عضو حلقه نیستی" } : { kind: "ok" }));
    box.enqueue(item("bad"));
    box.enqueue(item("good"));
    expect(await box.flush("u1")).toEqual({ synced: 1, refused: 1, blocked: false });
    expect(box.list()).toHaveLength(1);
    expect(box.list()[0]).toMatchObject({ id: "bad", error: "دیگر عضو حلقه نیستی" });
    await box.flush("u1"); // rejected items are not retried forever
    expect(box.list()).toHaveLength(1);
  });

  it("only the account that queued an item can send it", async () => {
    const { box, send } = setup();
    box.enqueue(item("mine", "u1"));
    box.enqueue(item("theirs", "u2"));
    await box.flush("u1");
    expect(send.mock.calls.map(([i]) => i.id)).toEqual(["mine"]);
    expect(box.list().map((i) => i.id)).toEqual(["theirs"]);
  });

  it("never flushes concurrently (two triggers in a row send each item once)", async () => {
    let release!: () => void;
    const gate = new Promise<void>((r) => (release = r));
    const { box, send } = setup(async () => (await gate, { kind: "ok" }));
    box.enqueue(item("a"));
    const first = box.flush("u1");
    expect(await box.flush("u1")).toEqual({ synced: 0, refused: 0, blocked: false });
    release();
    await first;
    expect(send).toHaveBeenCalledTimes(1);
  });

  it("survives corrupt storage, notifies subscribers, and clear() empties the key", () => {
    const { storage, box } = setup();
    storage.raw.set("jiring-outbox:v1", "{not json");
    expect(box.list()).toEqual([]);
    const spy = vi.fn();
    box.subscribe(spy);
    box.enqueue(item("a"));
    box.clear();
    expect(spy).toHaveBeenCalledTimes(2);
    expect(storage.raw.has("jiring-outbox:v1")).toBe(false);
  });

  it("list() is referentially stable until something changes", () => {
    const { box } = setup();
    box.enqueue(item("a"));
    expect(box.list()).toBe(box.list());
  });

  it("turns a stale edit into a conflict that points at the new version, and never retries it", async () => {
    const { box, send } = setup((i) => (i.target === "old" ? { kind: "conflict", message: "تغییر کرده", current: "new" } : { kind: "ok" }));
    box.enqueue({ ...item("e1"), kind: "edit", target: "old" });
    box.enqueue(item("a"));
    expect(await box.flush("u1")).toEqual({ synced: 1, refused: 1, blocked: false }); // the add still goes through
    expect(box.list()).toMatchObject([{ id: "e1", error: "تغییر کرده", conflict: { current: "new" } }]);
    await box.flush("u1");
    expect(send.mock.calls.filter(([i]) => i.id === "e1")).toHaveLength(1);
  });

  it("a newer change to the same expense replaces a waiting older one (edit, then delete)", () => {
    const { box } = setup();
    box.enqueue({ ...item("e1"), kind: "edit", target: "x" });
    box.enqueue({ ...item("v1"), kind: "void", target: "x" });
    box.enqueue({ ...item("e2"), kind: "edit", target: "y" });
    expect(box.list().map((i) => i.id)).toEqual(["v1", "e2"]);
  });

  it("treats items stored before edit/delete existed as adds", async () => {
    const { storage, send } = setup();
    storage.setItem("jiring-outbox:v1", JSON.stringify([{ id: "old", userId: "u1", circleId: "c1", body: {}, createdAt: 1 }]));
    const box = createOutbox({ storage, send });
    await box.flush("u1");
    expect(send.mock.calls[0]![0].kind ?? "add").toBe("add");
  });
});
