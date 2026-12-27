import { cx } from "@/lib/cx";

interface ChoiceProps<V extends string | number> {
  legend: string;
  name: string;
  options: readonly { value: V; label: string }[];
  value: V | null;
  onChange: (value: V) => void;
  /** What the first and last options mean. */
  ends?: readonly [string, string];
  mono?: boolean;
}

/** Radio inputs drawn as segments, so arrow keys and screen readers get the native behaviour. */
export function Choice<V extends string | number>(props: ChoiceProps<V>) {
  const { legend, name, options, value, onChange, ends, mono = false } = props;
  return (
    <fieldset role="radiogroup" aria-label={legend} className="min-w-0">
      <legend className="mb-1.5 flex w-full items-baseline justify-between text-small text-label">
        {legend}
        {ends && <span className="text-micro">{`1 ${ends[0]}, ${options.length} ${ends[1]}`}</span>}
      </legend>
      <div className="flex rounded-control border border-line">
        {options.map((option) => (
          <label
            key={option.value}
            className={cx(
              "tap relative flex flex-1 cursor-pointer items-center justify-center border-l border-line px-2 text-small",
              "transition-colors duration-[120ms] first:border-l-0 has-focus-visible:z-10 has-focus-visible:outline-2",
              "has-focus-visible:outline-offset-2 has-focus-visible:outline-ink",
              option.value === value ? "bg-ink text-bg" : "text-label hover:bg-raised hover:text-ink",
              mono && "num",
            )}
          >
            <input
              type="radio"
              name={name}
              value={option.value}
              checked={option.value === value}
              onChange={() => onChange(option.value)}
              className="absolute inset-0 cursor-pointer appearance-none outline-none"
            />
            <span className="pointer-events-none relative">{option.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
