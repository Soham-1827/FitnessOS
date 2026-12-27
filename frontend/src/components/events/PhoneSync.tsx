import type { ReactNode } from "react";

/** Short on purpose. The README carries the long version. */
export function PhoneSync() {
  return (
    <div className="min-w-0">
      <h3 className="text-small font-medium">Sync from your phone</h3>
      <p className="mt-1 max-w-prose text-small text-label">
        Use the Health Auto Export app, or your own Shortcut, to send each day over your home network. Until you set a token,
        this machine answers to nothing but itself.
      </p>
      <ol className="mt-4 border-t border-line text-small">
        <Step number={1}>
          In <Code>.env</Code>, set <Code>INGEST_TOKEN</Code> to a long random text, and <Code>ALLOWED_HOSTS</Code> to this
          machine&apos;s network address.
        </Step>
        <Step number={2}>
          Restart the API with <Code>--host 0.0.0.0</Code>.
        </Step>
        <Step number={3}>
          In the phone app, send JSON to{" "}
          <Code>http://YOUR-ADDRESS:8000
            <wbr />
            /api/ingest/health-export</Code>
        </Step>
        <Step number={4}>
          Add the header <Code>Authorization: Bearer YOUR-TOKEN</Code>
        </Step>
      </ol>
      <p className="mt-3 max-w-prose text-small text-label">
        Sending the same day again updates it. The connection is not encrypted, so keep this to a network you trust.
      </p>
    </div>
  );
}

function Step({ number, children }: { number: number; children: ReactNode }) {
  return (
    <li className="flex gap-4 border-b border-line py-2.5">
      <span aria-hidden className="num text-label">
        {number}
      </span>
      <span className="min-w-0 break-words">{children}</span>
    </li>
  );
}

function Code({ children }: { children: ReactNode }) {
  return <code className="num text-micro wrap-anywhere">{children}</code>;
}
