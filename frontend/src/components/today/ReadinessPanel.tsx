import { Scale } from "@/components/ui/Scale";
import { Section } from "@/components/ui/Section";
import { Prose } from "@/components/ui/Prose";
import type { Readiness, ReadinessComponent } from "@/lib/api/schema";
import { cx } from "@/lib/cx";
import { BAND } from "@/lib/format/labels";
import { NO_DATA, TONE_TEXT } from "@/lib/format/metric";

/** Where the bands change, from the design doc. Drawn as ticks only: the band itself comes from the API. */
const BAND_TICKS = [
  { at: 45, label: "45" },
  { at: 70, label: "70" },
];

interface ReadinessPanelProps {
  readiness: Readiness;
  /** The score shown before a check-in was saved on this visit. */
  scoreBefore: number | null;
}

export function ReadinessPanel({ readiness, scoreBefore }: ReadinessPanelProps) {
  const { score, band, components } = readiness;
  const look = band ? BAND[band] : null;
  const hasMoved = scoreBefore !== null && score !== null && scoreBefore !== score;

  return (
    <Section title="Readiness">
      {score === null ? (
        <div className="mb-4">
          <p className="text-reading">{NO_DATA}</p>
          <p className="mt-1 text-small text-label">Needs sleep or heart rate variability for today.</p>
        </div>
      ) : (
        <p className="mb-3 flex items-baseline gap-3">
          <span className="num text-figure">{score}</span>
          {look && <span className={cx("text-body font-medium", TONE_TEXT[look.tone])}>{look.label}</span>}
        </p>
      )}
      <Scale
        label="Readiness"
        value={score}
        valueText={score === null ? NO_DATA : `${score} of 100, ${look?.label ?? ""}`}
        max={100}
        targets={BAND_TICKS}
        tone={look?.tone}
      />
      <p role="status" className="mt-2 min-h-4 text-micro text-label">
        {hasMoved && (
          <>
            <span className="num">{scoreBefore}</span> before your check-in, <span className="num">{score}</span> now
          </>
        )}
      </p>
      <ul aria-label="What readiness is made of" className="mt-3">
        {components.map((component) => (
          <ComponentRow key={component.key} component={component} />
        ))}
      </ul>
      <p className="mt-3 text-micro text-label">A training guide, not a medical measure.</p>
    </Section>
  );
}

function ComponentRow({ component }: { component: ReadinessComponent }) {
  const { label, score, detail } = component;
  return (
    <li className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 border-t border-line py-2">
      <span className="text-small">{label}</span>
      <span className={cx("text-small", score === null ? "text-label" : "num")}>{score ?? NO_DATA}</span>
      <span className="col-span-2 text-micro text-label">
        <Prose>{detail}</Prose>
      </span>
    </li>
  );
}
