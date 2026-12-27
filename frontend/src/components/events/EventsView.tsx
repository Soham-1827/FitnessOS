"use client";

import { PageHeader } from "@/components/shell/PageHeader";
import { EventsSection } from "./EventsSection";
import { GoalsSection } from "./GoalsSection";
import { ImportSection } from "./ImportSection";

export function EventsView() {
  return (
    <>
      <PageHeader title="Events & Goals" />
      <div className="space-y-10 lg:space-y-12">
        <EventsSection />
        <GoalsSection />
        <ImportSection />
      </div>
    </>
  );
}
