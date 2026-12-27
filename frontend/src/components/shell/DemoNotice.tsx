"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/LazyConfirmDialog";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import { plural } from "@/lib/format/number";

/** Beside the name on phones, at the foot of the sidebar on wide screens. It arrives late, so it must not push anything. */
export function DemoNotice() {
  const [isConfirming, setIsConfirming] = useState(false);
  const toast = useToast();
  const clear = useMutation({
    mutationFn: async () => (await request("delete", "/api/demo-data")).data,
    onSuccess: ({ deleted }) => {
      setIsConfirming(false);
      toast({ message: `Demo data removed (${plural(deleted, "row")}).` });
    },
  });

  return (
    <section
      aria-label="Demo data"
      className="absolute top-0 right-10 flex h-12 items-center gap-x-3 text-small lg:static lg:mt-auto lg:h-auto lg:flex-col lg:items-start lg:border-t lg:border-line lg:pt-4"
    >
      <p className="max-sm:sr-only">Showing demo data.</p>
      <Button variant="link" onClick={() => setIsConfirming(true)}>
        Remove demo data
      </Button>
      {isConfirming && (
        <ConfirmDialog
          title="Remove demo data?"
          confirmLabel="Remove demo data"
          busyLabel="Removing"
          busy={clear.isPending}
          error={clear.error}
          onConfirm={() => clear.mutate()}
          onClose={() => {
            clear.reset();
            setIsConfirming(false);
          }}
        >
          <p>
            This deletes every demo workout, meal, reading and event. Anything you logged yourself stays. To get the demo
            back, run the seed script again.
          </p>
        </ConfirmDialog>
      )}
    </section>
  );
}
