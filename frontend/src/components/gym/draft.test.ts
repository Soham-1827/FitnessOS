import { describe, expect, it } from "vitest";
import { type ExerciseDraft, findExercise, isUntouched, newDraft, newExercise, newSet, repeatLastSet, toWorkout } from "./draft";

const bench = (sets: Parameters<typeof newSet>[0][]): ExerciseDraft => ({
  ...newExercise(),
  name: " Bench press ",
  sets: sets.map((set) => newSet(set)),
});

describe("repeatLastSet", () => {
  it("copies weight and reps but asks for effort again", () => {
    const before = bench([{ reps: "10", weight: "80", rpe: "8" }]);
    const { sets } = repeatLastSet(before);
    expect(sets).toHaveLength(2);
    expect(sets[1]).toMatchObject({ reps: "10", weight: "80", rpe: "" });
    expect(sets[1]?.id).not.toBe(sets[0]?.id);
    expect(before.sets).toHaveLength(1);
  });
});

describe("toWorkout", () => {
  it("turns the form into a request, leaving out empty rows", () => {
    const draft = {
      ...newDraft({ name: "Push", focus: "push" }),
      startedAt: "2026-12-27T18:30",
      duration: "55",
      exercises: [bench([{ reps: "10", weight: "82,5", rpe: "8.5" }, {}]), newExercise()],
    };
    const result = toWorkout(draft, "Asia/Kolkata");
    expect(result).toEqual({
      ok: true,
      body: {
        name: "Push",
        kind: "strength",
        started_at: "2026-12-27T13:00:00.000Z",
        duration_min: 55,
        distance_km: null,
        calories: null,
        notes: null,
        sets: [{ exercise: "Bench press", reps: 10, weight_kg: 82.5, rpe: 8.5, is_warmup: false }],
      },
    });
  });

  it("reads no weight as bodyweight and no effort as not logged", () => {
    const result = toWorkout({ ...newDraft({ name: "Pull", focus: "pull" }), exercises: [bench([{ reps: "8" }])] }, "UTC");
    expect(result.ok && result.body.sets?.[0]).toMatchObject({ weight_kg: 0, rpe: null });
  });

  it("points at each field that is wrong", () => {
    const exercise = { ...bench([{ reps: "0", rpe: "11" }]), name: "" };
    const result = toWorkout({ ...newDraft(), exercises: [exercise] }, "UTC");
    const setId = exercise.sets[0]?.id;
    expect(result.ok ? [] : Object.keys(result.errors).sort()).toEqual(
      ["name", `${exercise.id}.name`, `${setId}.reps`, `${setId}.rpe`].sort(),
    );
  });

  it("asks for sets when an exercise only has a name", () => {
    const exercise = bench([{}]);
    const result = toWorkout({ ...newDraft({ name: "Push", focus: "push" }), exercises: [exercise] }, "UTC");
    expect(result.ok ? {} : result.errors).toHaveProperty(`${exercise.id}.sets`);
  });

  it("ignores a distance typed before switching to strength", () => {
    const result = toWorkout({ ...newDraft({ name: "Push", focus: "push" }), distance: "5" }, "UTC");
    expect(result.ok && result.body.distance_km).toBeNull();
  });
});

describe("newDraft", () => {
  it("takes the name and type of the recommended session", () => {
    expect(newDraft({ name: "Mobility", focus: "mobility" })).toMatchObject({ name: "Mobility", kind: "mobility" });
    expect(newDraft({ name: "Easy run", focus: "cardio" }).kind).toBe("run");
    expect(newDraft({ name: "Legs", focus: "legs" }).kind).toBe("strength");
    expect(newDraft(null)).toMatchObject({ name: "", kind: "strength" });
  });
});

describe("helpers", () => {
  it("knows a form nobody has filled in", () => {
    expect(isUntouched(newDraft({ name: "Suggested", focus: "legs" }))).toBe(true);
    expect(isUntouched({ ...newDraft(), duration: "30" })).toBe(false);
  });

  it("finds an exercise however it is typed", () => {
    const known = [{ id: 1, name: "bench press" }] as unknown as Parameters<typeof findExercise>[0];
    expect(findExercise(known, " Bench Press ")?.id).toBe(1);
    expect(findExercise(known, "")).toBeUndefined();
  });
});
