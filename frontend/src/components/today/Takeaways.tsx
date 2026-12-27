import { Button } from "@/components/ui/Button";
import { Section } from "@/components/ui/Section";
import { Prose } from "@/components/ui/Prose";
import type { Briefing } from "@/lib/api/schema";
import type { TakeawayWriter } from "./useWriteTakeaways";

/** Titles say what is off in words, so the tone the API sends needs no colour of its own here. */
export function Takeaways({ briefing, writer }: { briefing: Briefing; writer: TakeawayWriter }) {
  return (
    <Section title="Takeaways" aside={<WriterStatus status={briefing.llm_status} writer={writer} />}>
      <ul className="grid gap-x-10 gap-y-6 md:auto-cols-fr md:grid-flow-col">
        {briefing.takeaways.map(({ title, body }) => (
          <li key={title} className="min-w-0">
            <h3 className="text-body">
              <Prose>{title}</Prose>
            </h3>
            <p className="mt-1 max-w-prose text-small text-label">
              <Prose>{body}</Prose>
            </p>
          </li>
        ))}
      </ul>
    </Section>
  );
}

/** Says nothing at all when no provider is configured. */
function WriterStatus({ status, writer }: { status: Briefing["llm_status"]; writer: TakeawayWriter }) {
  if (status === "off") return null;
  if (writer.isWriting) return <span role="status">Writing new takeaways</span>;
  if (status === "fresh") return null;
  const reason = status === "stale" ? "Your data changed since these were written." : "These are the standard takeaways.";
  return (
    <>
      <span className="hidden sm:inline">{writer.failed ? "The refresh did not work." : reason}</span>
      <Button variant="link" onClick={writer.write}>
        Refresh takeaways
      </Button>
    </>
  );
}
