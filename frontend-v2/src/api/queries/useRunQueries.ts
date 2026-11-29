import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../client";
import { queryKeys } from "../queryKeys";

const ACTIVE_RUN_STATUSES = new Set(["queued", "pending", "running"]);

export function useStrategiesQuery() {
  return useQuery({ queryKey: queryKeys.strategies(), queryFn: () => api.strategies() });
}

export function useRunsQuery(limit?: number, slim = false, tradeDate?: string) {
  return useQuery({
    queryKey: queryKeys.runs(limit, slim, tradeDate),
    queryFn: () => api.runs(limit, slim ? "slim" : undefined, tradeDate),
    refetchInterval: (query) =>
      query.state.data?.some((run) => ACTIVE_RUN_STATUSES.has(run.status)) ? 300_000 : false,
  });
}

export function useRunQuery(runId: string | null, refreshSignal = 0) {
  return useQuery({
    queryKey: [...queryKeys.run(runId ?? ""), refreshSignal],
    queryFn: () => api.runDetail(runId!),
    enabled: Boolean(runId),
    refetchInterval: (query) =>
      query.state.data && ACTIVE_RUN_STATUSES.has(query.state.data.status) ? 2_000 : false,
  });
}

export function useCreateRunMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: Record<string, unknown>) => api.createRun(payload),
    onSuccess: (result) => {
      queryClient.setQueryData(queryKeys.run(result.run.run_id), result.run);
      void queryClient.invalidateQueries({ queryKey: ["runs"] });
    },
  });
}
