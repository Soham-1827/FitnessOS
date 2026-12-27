"use client";

import { MutationCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { QuickAddProvider } from "@/components/quick-add/QuickAddProvider";
import { ToastProvider } from "@/components/ui/Toast";
import { ApiError, isUnreachable } from "@/lib/api/errors";
import { PREVIEW_KEY } from "@/lib/api/queries";
import { WATER_KEY } from "@/lib/api/useWater";

const RECONNECT_MS = 3000;

function createQueryClient(): QueryClient {
  const client: QueryClient = new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // The API is on this machine, so being offline must not pause anything.
        networkMode: "always",
        retry: (failures, error) => failures < 1 && error instanceof ApiError && error.status >= 500,
        refetchInterval: (query) => (isUnreachable(query.state.error) ? RECONNECT_MS : false),
      },
      mutations: { networkMode: "always", retry: false },
    },
    mutationCache: new MutationCache({
      // One log entry can move readiness, trends, streaks and gym numbers, and the API is local: refresh everything.
      onSettled: (_data, _error, _variables, _context, mutation) => {
        const isWater = mutation.options.mutationKey?.[0] === WATER_KEY[0];
        // Refetching between two quick taps would briefly drop the second one.
        if (isWater && client.isMutating({ mutationKey: WATER_KEY }) > 1) return;
        void client.invalidateQueries({ predicate: (query) => query.queryKey[0] !== PREVIEW_KEY });
      },
    }),
  });
  return client;
}

export function Providers({ children }: { children: ReactNode }) {
  const [client] = useState(createQueryClient);
  return (
    <QueryClientProvider client={client}>
      <ToastProvider>
        <QuickAddProvider>{children}</QuickAddProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}
