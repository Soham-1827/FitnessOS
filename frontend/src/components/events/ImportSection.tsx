"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useId, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { LoadError } from "@/components/ui/Notice";
import { Section } from "@/components/ui/Section";
import { errorHints, errorMessage } from "@/lib/api/errors";
import { batchesQuery } from "@/lib/api/queries";
import { UploadCancelled, uploadHealthExport } from "@/lib/api/upload";
import { formatNumber } from "@/lib/format/number";
import { BatchTable } from "./BatchTable";
import { PhoneSync } from "./PhoneSync";

export function ImportSection() {
  const batches = useQuery(batchesQuery);
  return (
    <Section id="apple-health" title="Apple Health">
      <div className="grid gap-x-16 gap-y-10 lg:grid-cols-2">
        <div className="min-w-0">
          <ImportForm />
          <h3 className="mt-8 mb-2 text-small font-medium">Recent imports</h3>
          {batches.data && <BatchTable batches={batches.data} />}
          {!batches.data && batches.error && (
            <LoadError what="recent imports" error={batches.error} onRetry={() => void batches.refetch()} />
          )}
        </div>
        <PhoneSync />
      </div>
    </Section>
  );
}

function ImportForm() {
  const inputId = useId();
  const input = useRef<HTMLInputElement>(null);
  const cancel = useRef<AbortController | null>(null);
  const [fraction, setFraction] = useState(0);

  const upload = useMutation({
    mutationFn: (file: File) => {
      cancel.current = new AbortController();
      setFraction(0);
      return uploadHealthExport(file, { onProgress: setFraction, signal: cancel.current.signal });
    },
    onSettled: () => {
      if (input.current) input.current.value = "";
    },
  });
  const wasCancelled = upload.error instanceof UploadCancelled;

  return (
    <div>
      <p className="max-w-prose text-small text-label">
        On your iPhone, open Health, tap your picture, then Export All Health Data. Bring the file here as it is. Importing the
        same file twice adds nothing.
      </p>
      <div className="mt-4">
        <label htmlFor={inputId} className="mb-1.5 block text-small text-label">
          Apple Health export
        </label>
        <input
          ref={input}
          id={inputId}
          type="file"
          accept=".zip,.xml,application/zip,text/xml,application/xml"
          disabled={upload.isPending}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) upload.mutate(file);
          }}
          className="tap block w-full rounded-control border border-line border-b-mark bg-surface text-small text-label file:mr-3 file:h-full file:min-h-8 max-md:file:min-h-11 pointer-coarse:file:min-h-11 file:cursor-pointer file:border-0 file:border-r file:border-line file:bg-raised file:px-3 file:text-ink disabled:opacity-50"
        />
      </div>

      <div role="status" className="mt-3 min-h-10 text-small">
        {upload.isPending && (
          <div className="flex items-center gap-4">
            <span className="text-label">
              {fraction < 1 ? (
                <>
                  Uploading <span className="num text-ink">{formatNumber(fraction * 100)}%</span>
                </>
              ) : (
                "Uploaded. Reading the records, which can take a few minutes for years of data."
              )}
            </span>
            {fraction < 1 && (
              <Button variant="link" onClick={() => cancel.current?.abort()}>
                Cancel upload
              </Button>
            )}
          </div>
        )}
        {upload.data && <ImportOutcome result={upload.data} />}
        {wasCancelled && <p className="text-label">Upload cancelled. Nothing was imported.</p>}
      </div>
      {upload.isError && !wasCancelled && (
        <p role="alert" className="text-small text-alert">
          Import failed. {[errorMessage(upload.error), ...errorHints(upload.error)].join(" ")}
        </p>
      )}
    </div>
  );
}

function ImportOutcome({ result }: { result: { inserted: number; updated: number; duplicates: number; skipped: number; status: string; error: string | null } }) {
  if (result.status === "failed") return <p className="text-alert">Import failed. {result.error}</p>;
  const { inserted, updated, duplicates, skipped } = result;
  return (
    <p>
      <span className="text-good">Imported.</span>{" "}
      <span className="num">{formatNumber(inserted)}</span> new, <span className="num">{formatNumber(updated)}</span> updated,{" "}
      <span className="num">{formatNumber(duplicates)}</span> already here,{" "}
      <span className="num">{formatNumber(skipped)}</span> skipped.
    </p>
  );
}
