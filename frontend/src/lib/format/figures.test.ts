import { expect, test } from "vitest";
import { splitFigures } from "./figures";

const figures = (sentence: string) =>
  splitFigures(sentence)
    .filter((part) => part.isFigure)
    .map((part) => part.text);

test.each([
  ["7.4 h, target 8 h", ["7.4", "8"]],
  ["You averaged 129 g. 200 g adds about 20 g.", ["129", "200", "20"]],
  ["Drink 2,750 ml before 07:15.", ["2,750", "07:15"]],
  ["Last 7 days at 1.03x your 4-week average", ["7", "1.03", "4"]],
  ["Not answered yet", []],
  ["", []],
])("%s", (sentence, expected) => {
  expect(figures(sentence)).toEqual(expected);
  expect(splitFigures(sentence).map((part) => part.text).join("")).toBe(sentence);
});
