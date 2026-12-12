"use client";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, unwrap } from "./client";
import type { components } from "./schema";

type S = components["schemas"];
export type Circle = S["Circle"];
export type Member = S["Membership"];
export type Expense = S["Expense"];
export type Settlement = S["Settlement"];
export type Balance = S["Balance"];
export type Transfer = S["Transfer"];
export type Notification = S["Notification"];
export type Summary = S["Summary"];
export type ExpenseIn = S["ExpenseInRequest"];

export const keys = {
  circles: ["circles"] as const,
  circle: (id: string) => ["circle", id] as const,
  of: (id: string, what: string, extra?: unknown) => ["circle", id, what, extra] as const,
  notifications: ["notifications"] as const,
};

const p = (circle_id: string) => ({ params: { path: { circle_id } } });

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: async () => unwrap(await api.GET("/api/v1/me/", {})) });

export function useUpdateMe() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (display_name: string) => unwrap(await api.PATCH("/api/v1/me/", { body: { display_name } })),
    onSuccess: () => qc.invalidateQueries(),
  });
}

export const useCircles = () =>
  useQuery({ queryKey: keys.circles, queryFn: async () => unwrap(await api.GET("/api/v1/circles/", {})) });

export const useCircle = (id: string) =>
  useQuery({ queryKey: keys.circle(id), queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/", p(id))) });

export const useMembers = (id: string) =>
  useQuery({
    queryKey: keys.of(id, "members"),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/members/", p(id))),
  });

/** Keyset-paged: each page costs the same however many expenses the circle has. */
export const useExpenses = (id: string, filters: { category?: string; q?: string } = {}) =>
  useInfiniteQuery({
    queryKey: keys.of(id, "expenses", filters),
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) =>
      unwrap(
        await api.GET("/api/v1/circles/{circle_id}/expenses/", {
          params: { path: { circle_id: id }, query: { ...filters, limit: 30, cursor: pageParam } },
        }),
      ),
    getNextPageParam: (last) => last.next ?? undefined,
    select: (d) => ({ expenses: d.pages.flatMap((pg) => pg.results) }),
  });

export const useBalances = (id: string) =>
  useQuery({
    queryKey: keys.of(id, "balances"),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/balances/", p(id))),
  });

export const usePlan = (id: string) =>
  useQuery({
    queryKey: keys.of(id, "plan"),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/settle-up/", p(id))),
  });

export const useSettlements = (id: string) =>
  useQuery({
    queryKey: keys.of(id, "settlements"),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/settlements/", p(id))),
  });

export const useSummary = (id: string) =>
  useQuery({
    queryKey: keys.of(id, "summary"),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/summary/", p(id))),
  });

export const useNotifications = () =>
  useQuery({
    queryKey: keys.notifications,
    queryFn: async () => unwrap(await api.GET("/api/v1/notifications/", {})),
    refetchInterval: 30_000,
  });

/** After any write in a circle, everything derived from the ledger is stale. */
function useInvalidateCircle(id: string) {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: keys.circle(id) });
}

export function useCreateCircle() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (name: string) => unwrap(await api.POST("/api/v1/circles/", { body: { name } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.circles }),
  });
}

export function useAddExpense(id: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (body: ExpenseIn) =>
      unwrap(
        await api.POST("/api/v1/circles/{circle_id}/expenses/", {
          ...p(id),
          body,
          headers: { "Idempotency-Key": crypto.randomUUID() }, // a retried tap on a flaky network is a no-op
        }),
      ),
    onSuccess: done,
  });
}

export function useVoidExpense(id: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (expense_id: string) =>
      unwrap(await api.DELETE("/api/v1/circles/{circle_id}/expenses/{expense_id}/", { params: { path: { circle_id: id, expense_id } } })),
    onSuccess: done,
  });
}

export function useAddGuest(id: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (name: string) =>
      unwrap(await api.POST("/api/v1/circles/{circle_id}/members/", { ...p(id), body: { name } })),
    onSuccess: done,
  });
}

export function useCreateInvite(id: string) {
  return useMutation({
    mutationFn: async () => unwrap(await api.POST("/api/v1/circles/{circle_id}/invites/", p(id))),
  });
}

export function useJoin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (token: string) =>
      unwrap(await api.POST("/api/v1/invites/{token}/join/", { params: { path: { token } }, body: {} })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.circles }),
  });
}

export function useRecordSettlement(id: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (body: S["SettlementInRequest"]) =>
      unwrap(await api.POST("/api/v1/circles/{circle_id}/settlements/", { ...p(id), body })),
    onSuccess: done,
  });
}

export function useSettlementAction(id: string, action: "confirm" | "reject") {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (settlement_id: string) => {
      const params = { params: { path: { circle_id: id, settlement_id } } };
      return unwrap(
        action === "confirm"
          ? await api.POST("/api/v1/circles/{circle_id}/settlements/{settlement_id}/confirm/", params)
          : await api.POST("/api/v1/circles/{circle_id}/settlements/{settlement_id}/reject/", params),
      );
    },
    onSuccess: done,
  });
}

export function usePayOnline(id: string) {
  return useMutation({
    mutationFn: async (settlement_id: string) =>
      unwrap(
        await api.POST("/api/v1/circles/{circle_id}/settlements/{settlement_id}/pay/", {
          params: { path: { circle_id: id, settlement_id } },
        }),
      ),
  });
}

export function useMarkNotificationsRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => unwrap(await api.POST("/api/v1/notifications/read/", { body: {} })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.notifications }),
  });
}
