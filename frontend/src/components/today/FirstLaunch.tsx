"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useOpenQuickAdd } from "@/components/quick-add/QuickAddProvider";
import { Button } from "@/components/ui/Button";
import type { TodayOut } from "@/lib/api/schema";

const SEED_COMMAND = "cd backend && uv run python -m scripts.seed_demo_data";

/** True until the first reading, meal, drink, workout or check-in arrives. */
export function isFirstLaunch(today: TodayOut): boolean {
  return (
    today.metrics.every(({ latest }) => latest === null) &&
    today.nutrition.meals.length === 0 &&
    today.water.logs.length === 0 &&
    today.workouts.length === 0 &&
    today.checkin === null
  );
}

export function FirstLaunch() {
  const openQuickAdd = useOpenQuickAdd();
  return (
    <section aria-label="Getting started" className="min-w-0 border-t border-line pt-3">
      <p className="mb-4 text-small font-medium">Nothing recorded yet</p>
      <h2 className="max-w-[20ch] text-display text-pretty">Give it a few days of data and it will plan your mornings</h2>
      <ol className="mt-8 border-t border-line">
        <Step
          title="Bring in Apple Health"
          action={
            <Link href="/events#apple-health" className="text-small underline underline-offset-4">
              Import an export
            </Link>
          }
        >
          Sleep, heart rate, steps and workouts from your watch. This is what readiness is built from.
        </Step>
        <Step
          title="Log something by hand"
          action={
            <Button variant="link" onClick={openQuickAdd}>
              Open quick add
            </Button>
          }
        >
          A glass of water, a meal, a set of bench press.
        </Step>
        <Step title="Or look around with demo data">
          Thirty days of made-up entries, removable in one click.
          <code className="num mt-2 block overflow-x-auto text-micro text-ink" tabIndex={0}>
            {SEED_COMMAND}
          </code>
        </Step>
      </ol>
    </section>
  );
}

function Step({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <li className="flex flex-wrap items-baseline justify-between gap-x-8 gap-y-2 border-b border-line py-4">
      <div className="min-w-0 max-w-prose">
        <h3 className="text-body">{title}</h3>
        <div className="text-small text-label">{children}</div>
      </div>
      {action}
    </li>
  );
}
