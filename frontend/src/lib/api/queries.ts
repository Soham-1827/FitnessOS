import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { request } from "./client";
import type { IngestResult } from "./schema";

/** Imports run on the server; look again while one is still going. */
const RUNNING_IMPORT_POLL_MS = 2000;

export const TODAY_KEY = ["today"] as const;

export const todayQuery = queryOptions({
  queryKey: TODAY_KEY,
  queryFn: async ({ signal }) => (await request("get", "/api/today", { signal })).data,
});

export const trendsQuery = (days: number) =>
  queryOptions({
    queryKey: ["trends", days],
    queryFn: async ({ signal }) => (await request("get", "/api/trends", { query: { days }, signal })).data,
    placeholderData: keepPreviousData,
  });

export const gymSummaryQuery = queryOptions({
  queryKey: ["gym-summary"],
  queryFn: async ({ signal }) => (await request("get", "/api/gym/summary", { signal })).data,
});

export const workoutsQuery = (limit: number) =>
  queryOptions({
    queryKey: ["workouts", limit],
    queryFn: ({ signal }) => request("get", "/api/workouts", { query: { limit }, signal }),
    placeholderData: keepPreviousData,
  });

export const exercisesQuery = queryOptions({
  queryKey: ["exercises"],
  queryFn: async ({ signal }) => (await request("get", "/api/exercises", { signal })).data,
});

export const exerciseProgressQuery = (exerciseId: number) =>
  queryOptions({
    queryKey: ["exercise-progress", exerciseId],
    queryFn: async ({ signal }) =>
      (await request("get", "/api/exercises/{exercise_id}/progress", { params: { exercise_id: exerciseId }, signal }))
        .data,
    placeholderData: keepPreviousData,
  });

export const planQuery = queryOptions({
  queryKey: ["plan"],
  queryFn: async ({ signal }) => (await request("get", "/api/plan", { signal })).data,
});

export type EventScope = "upcoming" | "past";

export const eventsQuery = (scope: EventScope) =>
  queryOptions({
    queryKey: ["events", scope],
    queryFn: async ({ signal }) => (await request("get", "/api/events", { query: { scope }, signal })).data,
  });

export const settingsQuery = queryOptions({
  queryKey: ["settings"],
  queryFn: async ({ signal }) => (await request("get", "/api/settings", { signal })).data,
});

export const batchesQuery = queryOptions({
  queryKey: ["ingest-batches"],
  queryFn: async ({ signal }) => (await request("get", "/api/ingest/batches", { query: { limit: 5 }, signal })).data,
  refetchInterval: ({ state }) =>
    state.data?.some((batch: IngestResult) => batch.status === "running") ? RUNNING_IMPORT_POLL_MS : false,
});

export const PREVIEW_KEY = "quick-add-preview";

/** Parsing is pure, so a phrase never needs asking twice. */
export const quickAddPreviewQuery = (text: string) =>
  queryOptions({
    queryKey: [PREVIEW_KEY, text],
    queryFn: async ({ signal }) => (await request("post", "/api/quick-add/preview", { body: { text }, signal })).data,
    staleTime: Infinity,
    retry: false,
  });
