"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Choice } from "@/components/ui/Choice";
import { Dialog } from "@/components/ui/Dialog";
import { SelectField, TextAreaField, TextField } from "@/components/ui/Field";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import { errorHints, errorMessage } from "@/lib/api/errors";
import type { EventIn, EventKind, EventOut } from "@/lib/api/schema";
import { EVENT_KIND, LEVEL, options } from "@/lib/format/labels";
import { type EventErrors, toEvent, toForm } from "./eventForm";

const KINDS = options(EVENT_KIND);
const LEVELS = options(LEVEL);

interface EventDialogProps {
  timezone: string;
  /** Leave out to add a new one. */
  event?: EventOut;
  onClose: () => void;
}

export function EventDialog({ timezone, event, onClose }: EventDialogProps) {
  const toast = useToast();
  const [form, setForm] = useState(() => toForm(event, timezone));
  const [errors, setErrors] = useState<EventErrors>({});

  const save = useMutation({
    mutationFn: async (body: EventIn) =>
      event
        ? request("put", "/api/events/{event_id}", { params: { event_id: event.id }, body })
        : request("post", "/api/events", { body }),
    onSuccess: ({ data }) => {
      onClose();
      toast({ message: event ? `Saved ${data.title}.` : `Added ${data.title}.` });
    },
  });

  const submit = () => {
    const converted = toEvent(form, timezone);
    setErrors(converted.ok ? {} : converted.errors);
    if (converted.ok) save.mutate(converted.body);
  };

  const text = (key: "title" | "starts" | "ends" | "notes") => ({
    value: form[key],
    onChange: (change: { target: { value: string } }) => setForm({ ...form, [key]: change.target.value }),
  });

  return (
    <Dialog title={event ? "Edit event" : "Add event"} onClose={onClose}>
      <form
        noValidate
        className="space-y-5"
        onSubmit={(submitted) => {
          submitted.preventDefault();
          submit();
        }}
      >
        <TextField label="Event name" maxLength={120} data-autofocus autoComplete="off" error={errors.title} {...text("title")} />
        <SelectField
          label="Kind"
          options={KINDS}
          value={form.kind}
          onChange={(change) => setForm({ ...form, kind: change.target.value as EventKind })}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Starts" type="datetime-local" error={errors.starts} hint={`Time in ${timezone}`} {...text("starts")} />
          <TextField label="Ends (optional)" type="datetime-local" error={errors.ends} {...text("ends")} />
        </div>
        <Choice
          legend="Demand on you"
          name="event-intensity"
          options={LEVELS}
          value={form.intensity}
          onChange={(intensity) => setForm({ ...form, intensity })}
        />
        <TextAreaField label="Notes (optional)" maxLength={2000} {...text("notes")} />
        <div className="flex flex-wrap items-center justify-end gap-2">
          <p role="alert" className="mr-auto text-small text-alert">
            {save.isError && `Not saved. ${[errorMessage(save.error), ...errorHints(save.error)].join(" ")}`}
          </p>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="primary" busy={save.isPending && "Saving"}>
            {event ? "Save event" : "Add event"}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
