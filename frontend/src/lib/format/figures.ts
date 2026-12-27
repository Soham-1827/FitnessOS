/** A number with its separators: 7.4, 2,750, 07:15. A full stop ending a sentence is not part of it. */
const FIGURE = /(\d+(?:[.,:]\d+)*)/;

export interface TextPart {
  text: string;
  isFigure: boolean;
}

/** Splits a sentence so its numbers can be set in the monospace face. Joining the parts gives it back. */
export function splitFigures(sentence: string): TextPart[] {
  return sentence
    .split(FIGURE)
    .map((text, index) => ({ text, isFigure: index % 2 === 1 }))
    .filter((part) => part.text !== "");
}
