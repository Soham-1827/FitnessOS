import Link from "next/link";

export default function NotFound() {
  return (
    <div className="border-t border-line pt-6">
      <h1 className="text-display">There is no page here</h1>
      <p className="mt-4 text-body text-label">
        Go to{" "}
        <Link href="/today" className="text-ink underline underline-offset-4">
          Today
        </Link>
        .
      </p>
    </div>
  );
}
