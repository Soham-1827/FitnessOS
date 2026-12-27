"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/components/ui/Toast";
import { formatNumber } from "@/lib/format/number";
import { request } from "./client";
import { errorMessage } from "./errors";
import { TODAY_KEY, todayQuery } from "./queries";
import { withoutWater, withWater } from "./water";

export const WATER_KEY = ["water"] as const;

// Negative, so a pending row can never be mistaken for a saved one.
let pendingId = 0;
const nextPendingId = () => (pendingId -= 1);

export function useRemoveWater() {
  const client = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationKey: WATER_KEY,
    mutationFn: (logId: number) => request("delete", "/api/water/{log_id}", { params: { log_id: logId } }),
    onMutate: async (logId) => {
      await client.cancelQueries({ queryKey: TODAY_KEY });
      const before = client.getQueryData(todayQuery.queryKey);
      const log = before?.water.logs.find(({ id }) => id === logId);
      client.setQueryData(todayQuery.queryKey, (today) => today && withoutWater(today, logId));
      return { log };
    },
    onError: (error, _logId, context) => {
      const log = context?.log;
      if (log) client.setQueryData(todayQuery.queryKey, (today) => today && withWater(today, log));
      toast({ failed: true, message: `Could not remove the water entry. ${errorMessage(error)}` });
    },
  });
}

export function useAddWater() {
  const client = useQueryClient();
  const toast = useToast();
  const remove = useRemoveWater();

  const add = useMutation({
    mutationKey: WATER_KEY,
    mutationFn: async (amount: number) =>
      (await request("post", "/api/water", { body: { amount_ml: amount } })).data,
    onMutate: async (amount) => {
      await client.cancelQueries({ queryKey: TODAY_KEY });
      const id = nextPendingId();
      const log = { id, amount_ml: amount, logged_at: new Date().toISOString(), source: "manual" as const };
      client.setQueryData(todayQuery.queryKey, (today) => today && withWater(today, log));
      return { id };
    },
    onSuccess: (saved, amount) =>
      toast({
        message: `Added ${formatNumber(amount)} ml of water.`,
        action: { label: "Undo", run: () => remove.mutate(saved.id) },
      }),
    onError: (error, amount, context) => {
      if (context) client.setQueryData(todayQuery.queryKey, (today) => today && withoutWater(today, context.id));
      toast({
        failed: true,
        message: `${formatNumber(amount)} ml was not saved, so the total was put back. ${errorMessage(error)}`,
        action: { label: "Try again", run: () => add.mutate(amount) },
      });
    },
  });
  return add;
}
