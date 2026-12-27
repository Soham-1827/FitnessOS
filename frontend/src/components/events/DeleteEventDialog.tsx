"use client";

import { useMutation } from "@tanstack/react-query";
import { ConfirmDialog } from "@/components/ui/LazyConfirmDialog";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import type { EventOut } from "@/lib/api/schema";

export function DeleteEventDialog({ event, onClose }: { event: EventOut; onClose: () => void }) {
  const toast = useToast();
  const remove = useMutation({
    mutationFn: () => request("delete", "/api/events/{event_id}", { params: { event_id: event.id } }),
    onSuccess: () => {
      onClose();
      toast({ message: `Deleted ${event.title}.` });
    },
  });
  return (
    <ConfirmDialog
      title="Delete event?"
      confirmLabel="Delete event"
      busyLabel="Deleting"
      busy={remove.isPending}
      error={remove.error}
      onConfirm={() => remove.mutate()}
      onClose={onClose}
    >
      <p>{event.title}. If it is within 48 hours, today&apos;s plan is worked out again without it.</p>
    </ConfirmDialog>
  );
}
