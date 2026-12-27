import { Button } from "@/components/ui/Button";
import { API_URL } from "@/lib/api/base";

const START_COMMAND = "cd backend && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000";

/** Nothing has loaded yet, so this takes the page. */
export function OfflinePage({ onRetry }: { onRetry: () => void }) {
  return (
    <div role="alert" className="max-w-2xl border-t border-line pt-6">
      <h1 className="text-display">The API is not answering</h1>
      <p className="mt-4 text-body text-label">
        Nothing came back from <span className="num text-small text-ink">{API_URL}</span>. Start it from the repo folder,
        and this page will connect on its own.
      </p>
      <pre className="num mt-6 overflow-x-auto border border-line bg-surface p-4 text-small" tabIndex={0}>
        <code>{START_COMMAND}</code>
      </pre>
      <p className="mt-4 text-small text-label">
        Already running? Check that Postgres is up, and that this page&apos;s address is listed in{" "}
        <span className="num text-micro text-ink">FRONTEND_ORIGINS</span>.
      </p>
      <Button className="mt-6" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}

/** Something is on screen already: say that it is old, and leave it readable. */
export function OfflineStrip({ onRetry }: { onRetry: () => void }) {
  return (
    <div
      role="alert"
      className="mb-6 flex flex-wrap items-center justify-between gap-x-6 gap-y-1 border-b border-caution pb-2 text-small"
    >
      <p>
        <span className="text-caution">Not connected.</span> This is the last data that loaded. New entries cannot be saved.
      </p>
      <Button variant="link" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
