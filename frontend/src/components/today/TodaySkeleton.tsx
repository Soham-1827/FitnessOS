import { LoadingNote, RuledSkeleton, Skeleton } from "@/components/ui/Skeleton";

export function TodaySkeleton() {
  return (
    <div>
      <LoadingNote what="today" />
      <div className="grid gap-x-16 gap-y-10 lg:grid-cols-[minmax(0,1fr)_20rem] lg:gap-y-12">
        <div className="space-y-10 lg:space-y-12">
          <div className="border-t border-line pt-3">
            <Skeleton className="mb-4 h-5 w-24" />
            <Skeleton className="h-[2.2em] w-full max-w-md text-display" />
            <Skeleton className="mt-4 h-12 w-full max-w-prose" />
            <RuledSkeleton className="mt-6 h-64" />
          </div>
          <div className="grid gap-x-12 gap-y-10 xl:grid-cols-2">
            <RuledSkeleton className="h-56" />
            <RuledSkeleton className="h-56" />
          </div>
        </div>
        <div className="border-t border-line pt-3">
          <Skeleton className="mb-5 h-8 w-24" />
          <Skeleton className="h-16 w-32" />
          <RuledSkeleton className="mt-6 h-72" />
        </div>
      </div>
    </div>
  );
}
