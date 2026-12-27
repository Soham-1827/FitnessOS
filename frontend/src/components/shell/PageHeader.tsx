import type { ReactNode } from "react";
import { QuickAddTrigger } from "@/components/quick-add/QuickAddTrigger";

export function PageHeader({ title, detail }: { title: string; detail?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between lg:mb-12">
      <div className="flex min-h-8 items-baseline gap-3">
        <h1 className="text-title">{title}</h1>
        {detail && <p className="text-small text-label">{detail}</p>}
      </div>
      <QuickAddTrigger />
    </header>
  );
}
