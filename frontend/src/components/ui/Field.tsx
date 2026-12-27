import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { cx } from "@/lib/cx";

export const CONTROL = cx(
  "tap w-full rounded-control border border-line border-b-mark bg-surface px-2.5 text-body text-ink",
  "transition-colors duration-[120ms] hover:border-b-ink aria-invalid:border-b-alert",
);

interface FieldShellProps {
  id: string;
  label: string;
  unit?: string;
  hint?: ReactNode;
  error?: string | null;
  className?: string;
  children: ReactNode;
}

function FieldShell({ id, label, unit, hint, error, className, children }: FieldShellProps) {
  return (
    <div className={cx("min-w-0", className)}>
      <label htmlFor={id} className="mb-1.5 flex items-baseline justify-between gap-2 text-small text-label">
        {label}
        {unit && <span className="num text-micro">{unit}</span>}
      </label>
      {children}
      {hint && !error && (
        <p id={`${id}-note`} className="mt-1.5 text-micro text-label">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-note`} className="mt-1.5 text-micro text-alert">
          {error}
        </p>
      )}
    </div>
  );
}

interface Extra {
  label: string;
  unit?: string;
  hint?: ReactNode;
  error?: string | null;
}

const described = (id: string, { hint, error }: Extra) => (hint || error ? `${id}-note` : undefined);

type TextFieldProps = Extra & InputHTMLAttributes<HTMLInputElement>;

export function TextField({ label, unit, hint, error, className, ...input }: TextFieldProps) {
  const id = useId();
  const numeric = input.type === "number" || input.type === "datetime-local";
  return (
    <FieldShell {...{ id, label, unit, hint, error, className }}>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={described(id, { label, hint, error })}
        className={cx(CONTROL, numeric && "num")}
        {...input}
      />
    </FieldShell>
  );
}

type SelectFieldProps = Extra &
  SelectHTMLAttributes<HTMLSelectElement> & { options: { value: string | number; label: string }[] };

export function SelectField({ label, unit, hint, error, className, options, ...select }: SelectFieldProps) {
  const id = useId();
  return (
    <FieldShell {...{ id, label, unit, hint, error, className }}>
      <select id={id} aria-describedby={described(id, { label, hint, error })} className={CONTROL} {...select}>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </FieldShell>
  );
}

type TextAreaFieldProps = Extra & TextareaHTMLAttributes<HTMLTextAreaElement>;

export function TextAreaField({ label, unit, hint, error, className, ...area }: TextAreaFieldProps) {
  const id = useId();
  return (
    <FieldShell {...{ id, label, unit, hint, error, className }}>
      <textarea
        id={id}
        rows={2}
        aria-invalid={error ? true : undefined}
        aria-describedby={described(id, { label, hint, error })}
        className={cx(CONTROL, "py-2")}
        {...area}
      />
    </FieldShell>
  );
}
