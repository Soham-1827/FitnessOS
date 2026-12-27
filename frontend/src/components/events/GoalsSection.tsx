"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { SelectField, TextField } from "@/components/ui/Field";
import { LoadError } from "@/components/ui/Notice";
import { Section } from "@/components/ui/Section";
import { LoadingNote, RuledSkeleton } from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import { errorHints, errorMessage } from "@/lib/api/errors";
import { settingsQuery } from "@/lib/api/queries";
import type { SettingsIn, SettingsOut } from "@/lib/api/schema";
import { browserZone, zoneOptions } from "@/lib/time/browserZone";
import { GOAL_GROUPS, type GoalErrors, type GoalsForm, toGoalsForm, toSettings } from "./goals";

export function GoalsSection() {
  const { data, error, refetch } = useQuery(settingsQuery);
  return (
    <Section title="Goals">
      {data && <GoalsFields settings={data} />}
      {!data && error && <LoadError what="your goals" error={error} onRetry={() => void refetch()} />}
      {!data && !error && (
        <>
          <LoadingNote what="your goals" />
          <RuledSkeleton className="h-96" />
        </>
      )}
    </Section>
  );
}

function GoalsFields({ settings }: { settings: SettingsOut }) {
  const toast = useToast();
  // Null until something is typed, so a change made elsewhere still shows up here.
  const [draft, setDraft] = useState<GoalsForm | null>(null);
  const [errors, setErrors] = useState<GoalErrors>({});
  const form = draft ?? toGoalsForm(settings);
  const zones = useMemo(
    () => zoneOptions(settings.timezone, browserZone()).map((zone) => ({ value: zone, label: zone.replaceAll("_", " ") })),
    [settings.timezone],
  );

  const save = useMutation({
    mutationFn: (body: SettingsIn) => request("put", "/api/settings", { body }),
    onSuccess: () => {
      setDraft(null);
      toast({ message: "Goals saved. Today's targets are updated." });
    },
  });

  const submit = () => {
    const converted = toSettings(form);
    setErrors(converted.ok ? {} : converted.errors);
    if (converted.ok) save.mutate(converted.body);
  };

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <div className="space-y-8">
        {GOAL_GROUPS.map(({ title, goals }) => (
          <fieldset key={title} className="min-w-0">
            <legend className="mb-3 text-small font-medium">{title}</legend>
            <div className="grid grid-cols-2 gap-x-6 gap-y-5 md:grid-cols-3 lg:grid-cols-5">
              {goals.map(({ key, label, unit, min, max, decimals, hint }) => (
                <TextField
                  key={key}
                  label={label}
                  unit={unit}
                  hint={hint}
                  type="number"
                  inputMode={decimals ? "decimal" : "numeric"}
                  min={min}
                  max={max}
                  step={decimals ? "any" : 1}
                  value={form[key]}
                  error={errors[key]}
                  onChange={(event) => setDraft({ ...form, [key]: event.target.value })}
                />
              ))}
            </div>
          </fieldset>
        ))}
        <SelectField
          label="Timezone"
          className="max-w-sm"
          hint="Decides when one day ends and the next begins."
          options={zones}
          value={form.timezone}
          onChange={(event) => setDraft({ ...form, timezone: event.target.value })}
        />
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-2">
        <Button type="submit" variant="primary" busy={save.isPending && "Saving"}>
          Save goals
        </Button>
        {draft && (
          <Button
            onClick={() => {
              setDraft(null);
              setErrors({});
            }}
          >
            Discard changes
          </Button>
        )}
        <p role="alert" className="ml-2 text-small text-alert">
          {Object.keys(errors).length > 0 && "Not saved. Check the marked fields."}
          {save.isError && `Not saved. ${[errorMessage(save.error), ...errorHints(save.error)].join(" ")}`}
        </p>
      </div>
    </form>
  );
}
