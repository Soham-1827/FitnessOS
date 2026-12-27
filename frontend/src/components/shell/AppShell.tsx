"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import Link from "next/link";
import type { ReactNode } from "react";
import { isUnreachable } from "@/lib/api/errors";
import { todayQuery } from "@/lib/api/queries";
import type { Theme } from "@/lib/theme";
import { DemoNotice } from "./DemoNotice";
import { Nav } from "./Nav";
import { ThemeToggle } from "./ThemeToggle";

// This app's own server is still up when the API is not, so these can wait until they are needed.
const OfflinePage = dynamic(() => import("./Offline").then((module) => module.OfflinePage));
const OfflineStrip = dynamic(() => import("./Offline").then((module) => module.OfflineStrip));

export function AppShell({ initialTheme, children }: { initialTheme: Theme; children: ReactNode }) {
  const today = useQuery(todayQuery);
  const offline = isUnreachable(today.error);
  const retry = () => void today.refetch();

  return (
    <div className="lg:grid lg:min-h-dvh lg:grid-cols-[13rem_minmax(0,1fr)]">
      <a
        href="#content"
        className="fixed top-2 left-2 z-30 -translate-y-20 rounded-control bg-ink px-3 py-2 text-small text-bg focus:translate-y-0"
      >
        Skip to content
      </a>

      <header className="px-4 sm:px-8 lg:border-r lg:border-line lg:bg-surface lg:px-5">
        <div className="relative flex flex-col lg:sticky lg:top-0 lg:h-dvh lg:py-6">
          <div className="flex h-12 items-center justify-between lg:mb-6 lg:h-8">
            <Link href="/today" className="text-small font-medium">
              Fitness OS
            </Link>
            <ThemeToggle initialTheme={initialTheme} />
          </div>
          <div className="border-b border-line lg:border-0">
            <Nav />
          </div>
          {today.data?.has_demo_data && <DemoNotice />}
        </div>
      </header>

      <main id="content" tabIndex={-1} className="min-w-0 px-4 pt-6 pb-24 outline-none sm:px-8 lg:px-12 lg:pt-6">
        <div className="mx-auto max-w-[70rem]">
          {offline && today.data && <OfflineStrip onRetry={retry} />}
          {offline && !today.data ? <OfflinePage onRetry={retry} /> : children}
        </div>
      </main>
    </div>
  );
}
