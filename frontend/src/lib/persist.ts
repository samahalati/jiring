import { createSyncStoragePersister } from "@tanstack/query-sync-storage-persister";

/** The last data the user saw, kept so the app opens offline. Per device, wiped on logout. */
export const persister = createSyncStoragePersister({
  storage: typeof window === "undefined" ? undefined : window.localStorage,
  key: "jiring-rq:v1",
  throttleTime: 1000,
});

export const PERSIST_MAX_AGE = 7 * 24 * 3600 * 1000;
