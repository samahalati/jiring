"use client";
import { MutationCache, QueryClient } from "@tanstack/react-query";
import { PersistQueryClientProvider } from "@tanstack/react-query-persist-client";
import { useState } from "react";
import { Toaster } from "@/components/ui/Toaster";
import { ApiError } from "@/lib/api/client";
import { PERSIST_MAX_AGE, persister } from "@/lib/persist";
import { toast } from "@/lib/toast";

const online = () => typeof navigator === "undefined" || navigator.onLine;

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 15_000,
            gcTime: PERSIST_MAX_AGE, // must be >= the persister's maxAge or restored data is evicted
            networkMode: "offlineFirst", // try once, then fail with a readable error instead of spinning forever
            retry: (n) => online() && n < 1,
            refetchOnWindowFocus: true,
          },
          mutations: { networkMode: "always" }, // offline writes fail loudly; only the expense outbox queues
        },
        // Mutations like "void" / "settle" have no inline error UI: tell the user why nothing happened.
        mutationCache: new MutationCache({ onError: (e) => e instanceof ApiError && e.code === "offline" && toast(e.message) }),
      }),
  );
  return (
    <PersistQueryClientProvider
      client={client}
      persistOptions={{
        persister,
        maxAge: PERSIST_MAX_AGE,
        buster: "v1",
        dehydrateOptions: { shouldDehydrateQuery: (q) => q.state.status === "success" && q.queryKey[0] !== "places" },
      }}
    >
      {children}
      <Toaster />
    </PersistQueryClientProvider>
  );
}
