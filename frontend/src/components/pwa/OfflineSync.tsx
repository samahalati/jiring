"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { useMe } from "@/lib/api/hooks";
import { flushOutbox, usePending } from "@/lib/offline";

/** Sends the queued expenses whenever there is a reason to believe the network is back:
 * the `online` event, the tab becoming visible, app start, and a slow heartbeat for lie-fi. */
export function OfflineSync() {
  const qc = useQueryClient();
  const userId = useMe().data?.id;
  const waiting = usePending(userId).filter((i) => !i.error).length;
  useEffect(() => {
    if (!userId || !waiting || !navigator.onLine) return;
    void flushOutbox(userId).then((n) => { if (n) void qc.invalidateQueries(); }); // a change just queued or re-targeted: don't wait for the heartbeat
  }, [userId, waiting, qc]);
  useEffect(() => {
    if (!userId) return;
    const run = async () => {
      if (await flushOutbox(userId)) qc.invalidateQueries(); // the synced expenses now exist server-side
    };
    const onVisible = () => document.visibilityState === "visible" && void run();
    void run();
    window.addEventListener("online", run);
    document.addEventListener("visibilitychange", onVisible);
    const t = setInterval(run, 30_000);
    return () => {
      window.removeEventListener("online", run);
      document.removeEventListener("visibilitychange", onVisible);
      clearInterval(t);
    };
  }, [userId, qc]);
  return null;
}
