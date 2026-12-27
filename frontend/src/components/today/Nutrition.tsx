"use client";

import { useMutation } from "@tanstack/react-query";
import { useOpenQuickAdd } from "@/components/quick-add/QuickAddProvider";
import { Button } from "@/components/ui/Button";
import { Scale } from "@/components/ui/Scale";
import { Section } from "@/components/ui/Section";
import { useToast } from "@/components/ui/Toast";
import { request } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import type { MealOut, NutritionToday, Progress } from "@/lib/api/schema";
import { formatTime } from "@/lib/format/date";
import { formatNumber, plural } from "@/lib/format/number";
import { EntryList, EntryRow } from "./EntryList";
import { goalScale, Reading } from "./Reading";

export function Nutrition({ nutrition, timezone }: { nutrition: NutritionToday; timezone: string }) {
  const openQuickAdd = useOpenQuickAdd();
  const remove = useRemoveMeal();
  const { calories, meals } = nutrition;

  return (
    <Section
      title="Calories and macros"
      aside={
        <Button variant="quiet" onClick={openQuickAdd}>
          Log a meal
        </Button>
      }
    >
      <Reading progress={calories} unit="kcal" />
      <Scale label="Calories" {...goalScale(calories, "kcal")} />
      <dl className="mt-5 space-y-2">
        <Macro label="Protein" progress={nutrition.protein_g} />
        <Macro label="Carbs" progress={nutrition.carbs_g} />
        <Macro label="Fat" progress={nutrition.fat_g} />
      </dl>
      {meals.length > 0 && (
        <EntryList summary={plural(meals.length, "meal")}>
          {meals.map((meal) => {
            const time = formatTime(meal.logged_at, timezone);
            return (
              <EntryRow
                key={meal.id}
                time={time}
                removeLabel={`Remove ${meal.description} at ${time}`}
                onRemove={() => remove.mutate(meal)}
              >
                <span className="flex flex-wrap items-baseline justify-between gap-x-4">
                  <span className="min-w-0 break-words">{meal.description}</span>
                  <span className="num text-label">{mealNumbers(meal)}</span>
                </span>
              </EntryRow>
            );
          })}
        </EntryList>
      )}
    </Section>
  );
}

function mealNumbers({ calories, protein_g: protein }: MealOut): string {
  const energy = `${formatNumber(calories)} kcal`;
  return protein === null ? energy : `${energy}, ${formatNumber(protein)} g protein`;
}

function Macro({ label, progress }: { label: string; progress: Progress }) {
  const { value, target, base_target: usual } = progress;
  return (
    <div className="grid grid-cols-[3.5rem_minmax(0,1fr)_6.5rem] items-end gap-4">
      <dt className="text-small text-label">{label}</dt>
      <dd className="contents">
        <Scale label={label} size="small" {...goalScale(progress, "g")} />
        <span className="num text-right text-small">
          {formatNumber(value)}
          <span className="text-label">
            {" "}
            of {formatNumber(target)} g{target !== usual && <span className="sr-only">, usually {formatNumber(usual)}</span>}
          </span>
        </span>
      </dd>
    </div>
  );
}

/** Undo puts the same meal back, at the same time. */
function useRemoveMeal() {
  const toast = useToast();
  const restore = useMutation({
    mutationFn: ({ description, calories, protein_g, carbs_g, fat_g, logged_at }: MealOut) =>
      request("post", "/api/meals", { body: { description, calories, protein_g, carbs_g, fat_g, logged_at } }),
    onError: (error) => toast({ failed: true, message: `Could not put the meal back. ${errorMessage(error)}` }),
  });
  return useMutation({
    mutationFn: ({ id }: MealOut) => request("delete", "/api/meals/{log_id}", { params: { log_id: id } }),
    onSuccess: (_result, meal) =>
      toast({
        message: `Removed ${meal.description}.`,
        action: { label: "Undo", run: () => restore.mutate(meal) },
      }),
    onError: (error) => toast({ failed: true, message: `Could not remove the meal. ${errorMessage(error)}` }),
  });
}
