import { api } from "./api/client";

export const pushSupported = () => typeof window !== "undefined" && "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

const toKey = (b64url: string) => {
  const pad = "=".repeat((4 - (b64url.length % 4)) % 4);
  const raw = atob((b64url + pad).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
};

async function registration() {
  return navigator.serviceWorker.ready;
}

export const currentSubscription = async () => (await registration()).pushManager.getSubscription();

/** Ask permission, subscribe this device with the server's VAPID key, and register it with the API. */
export async function enablePush(publicKey: string): Promise<"on" | "denied"> {
  if ((await Notification.requestPermission()) !== "granted") return "denied";
  const sub = await (await registration()).pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: toKey(publicKey) });
  const json = sub.toJSON();
  const res = await fetch("/api/v1/notifications/push/", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ endpoint: json.endpoint, keys: json.keys }) });
  if (!res.ok) {
    await sub.unsubscribe(); // never leave a device subscribed that the server doesn't know about
    throw new Error("register failed");
  }
  return "on";
}

/** Stop pushes to this device (also on logout: a shared phone must not buzz for the previous user). */
export async function disablePush(): Promise<void> {
  if (!pushSupported()) return;
  const sub = await currentSubscription();
  if (!sub) return;
  await fetch("/api/v1/notifications/push/", { method: "DELETE", headers: { "content-type": "application/json" }, body: JSON.stringify({ endpoint: sub.endpoint }) }).catch(() => undefined);
  await sub.unsubscribe();
}

export const pushConfig = async () => (await api.GET("/api/v1/notifications/push/config/", {})).data;
