import { splitFigures } from "@/lib/format/figures";

/** Sentence text from the API with every number in the monospace face. */
export function Prose({ children }: { children: string }) {
  return splitFigures(children).map((part, index) =>
    part.isFigure ? (
      <span key={index} className="num">
        {part.text}
      </span>
    ) : (
      part.text
    ),
  );
}
