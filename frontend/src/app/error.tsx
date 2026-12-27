"use client";

import { Button } from "@/components/ui/Button";

export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  return (
    <div role="alert" className="border-t border-line pt-6">
      <h1 className="text-display">This view stopped working</h1>
      <p className="mt-4 text-body text-label">Your data is safe. Try the view again, or reload the page.</p>
      <Button className="mt-6" onClick={retry}>
        Try again
      </Button>
    </div>
  );
}
