"use client";
import { keepPreviousData, useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { submitChange } from "../offline";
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
export type Trip = S["Trip"];
export type TripDetail = S["TripDetail"];
export type TripIn = S["TripCreateRequest"];
export type Itinerary = S["ItineraryItem"];
export type Packing = S["PackingItem"];
export type Reservation = S["Reservation"];
export type Poll = S["Poll"];
export type Nowruz = S["Nowruz"];
export type Ingredient = S["Ingredient"];
export type Recipe = S["Recipe"];
export type RecipeIn = S["RecipeInRequest"];
export type RecipeDraft = S["Draft"];
export type RecipeImportJob = S["RecipeImport"];
export type PlanEntry = S["PlanEntry"];
export type Shopping = S["Shopping"];
export type PantryItem = S["PantryItem"];
export type Match = S["Match"];
export type Today = S["Today"];
export type CalendarMonth = S["CalendarMonth"];
export type CalendarDay = S["CalendarDay"];
export type DayNote = S["DayNote"];
export type BudgetRow = S["BudgetRow"];
type BudgetIn = S["BudgetInRequest"];
export type Recurring = S["Recurring"];
export type RecurringIn = S["RecurringInRequest"];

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
export const useExpenses = (id: string, filters: { category?: string; q?: string; tag?: string } = {}) =>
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

export const useRecurring = (id: string) =>
  useQuery({
    queryKey: keys.of(id, "recurring"),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/recurring/", p(id))),
  });

export function useAddRecurring(id: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (body: RecurringIn) => unwrap(await api.POST("/api/v1/circles/{circle_id}/recurring/", { ...p(id), body })),
    onSuccess: done,
  });
}

export function useSetRecurringActive(id: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (v: { recurring_id: string; active: boolean }) =>
      unwrap(await api.PATCH("/api/v1/circles/{circle_id}/recurring/{recurring_id}/", { params: { path: { circle_id: id, recurring_id: v.recurring_id } }, body: { active: v.active } })),
    onSuccess: done,
  });
}

export function useRemoveRecurring(id: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (recurring_id: string) =>
      unwrap(await api.DELETE("/api/v1/circles/{circle_id}/recurring/{recurring_id}/", { params: { path: { circle_id: id, recurring_id } } })),
    onSuccess: done,
  });
}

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

export const useBudgets = (id: string) =>
  useQuery({
    queryKey: keys.of(id, "budgets"),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/budgets/", p(id))),
  });

export function useBudgetActions(id: string) {
  const done = useInvalidateCircle(id); // also refreshes today's warnings
  const save = useMutation({
    mutationFn: async (body: BudgetIn) => unwrap(await api.PUT("/api/v1/circles/{circle_id}/budgets/", { ...p(id), body })),
    onSuccess: done,
  });
  const remove = useMutation({
    mutationFn: async (category: string) =>
      unwrap(await api.DELETE("/api/v1/circles/{circle_id}/budgets/{category}/", { params: { path: { circle_id: id, category } } })),
    onSuccess: done,
  });
  return { save, remove };
}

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

/** Adds now, or queues on this device when offline (same Idempotency-Key either way, so a retry is a no-op). */
export function useAddExpense(id: string) {
  const done = useInvalidateCircle(id);
  const userId = useMe().data?.id ?? "";
  return useMutation({
    mutationFn: (body: ExpenseIn) => submitChange("add", id, body, userId),
    onSuccess: (r) => {
      if (!r.queued) done();
    },
  });
}

/** Edit and delete go through the same queue as add: offline they wait on the device, and a change
 * someone else made first comes back as a conflict instead of overwriting it. */
export function useChangeExpense(id: string) {
  const done = useInvalidateCircle(id);
  const userId = useMe().data?.id ?? "";
  const run = (kind: "edit" | "void") => (v: { expense: string; body?: Partial<ExpenseIn> }) => submitChange(kind, id, v.body ?? {}, userId, v.expense);
  const onSuccess = (r: { queued: boolean }) => {
    if (!r.queued) done();
  };
  return { edit: useMutation({ mutationFn: run("edit"), onSuccess }), remove: useMutation({ mutationFn: run("void"), onSuccess }) };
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

// ---- Safar ---------------------------------------------------------------------------------
const tp = (circle_id: string, trip_id: string) => ({ params: { path: { circle_id, trip_id } } });
const itemPath = (circle_id: string, trip_id: string, id: string) => ({ params: { path: { circle_id, trip_id, id } } });

export const useTrips = (id: string) =>
  useQuery({ queryKey: keys.of(id, "trips"), queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/trips/", p(id))) });

export const useTrip = (id: string, trip: string) =>
  useQuery({ queryKey: keys.of(id, "trip", [trip]), queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/trips/{trip_id}/", tp(id, trip))) });

export const useNowruz = (year?: number) =>
  useQuery({
    queryKey: ["nowruz", year],
    staleTime: Infinity,
    queryFn: async () => unwrap(await api.GET("/api/v1/safar/nowruz/", { params: { query: { year } } })),
  });

export function useCreateTrip(id: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (body: TripIn) => unwrap(await api.POST("/api/v1/circles/{circle_id}/trips/", { ...p(id), body })),
    onSuccess: done,
  });
}

export function useUpdateTrip(id: string, trip: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async (body: Partial<S["Trip"]>) =>
      unwrap(await api.PATCH("/api/v1/circles/{circle_id}/trips/{trip_id}/", { ...tp(id, trip), body })),
    onSuccess: done,
  });
}

export function useDeleteTrip(id: string, trip: string) {
  const done = useInvalidateCircle(id);
  return useMutation({
    mutationFn: async () => unwrap(await api.DELETE("/api/v1/circles/{circle_id}/trips/{trip_id}/", tp(id, trip))),
    onSuccess: done,
  });
}

/** List + add/patch/remove for a trip's child resource; one place keeps the cache keys consistent. */
function useChild<T>(id: string, trip: string, what: "itinerary" | "packing" | "reservations") {
  const qc = useQueryClient();
  const base = `/api/v1/circles/{circle_id}/trips/{trip_id}/${what}/` as const;
  const done = () => qc.invalidateQueries({ queryKey: keys.circle(id) }); // summary + budget depend on every child
  // openapi-fetch paths are literal types; the three children share one shape, hence the narrow casts.
  const client = api as unknown as Record<"GET" | "POST" | "PATCH" | "DELETE", (path: string, init: unknown) => Promise<{ data?: unknown; error?: unknown; response: Response }>>;
  const list = useQuery({ queryKey: keys.of(id, "trip", [trip, what]), queryFn: async () => unwrap(await client.GET(base, tp(id, trip))) as T[] });
  const add = useMutation({ mutationFn: async (body: object) => unwrap(await client.POST(base, { ...tp(id, trip), body })), onSuccess: done });
  const patch = useMutation({
    mutationFn: async ({ item, body }: { item: string; body: object }) => unwrap(await client.PATCH(`${base}{id}/`, { ...itemPath(id, trip, item), body })),
    onSuccess: done,
  });
  const remove = useMutation({ mutationFn: async (item: string) => unwrap(await client.DELETE(`${base}{id}/`, itemPath(id, trip, item))), onSuccess: done });
  return { list, add, patch, remove };
}
export const useItinerary = (id: string, trip: string) => useChild<Itinerary>(id, trip, "itinerary");
/** Place suggestions (Neshan when the server has a key). `enabled:false` means stay free-text. */
export const usePlaces = (q: string) =>
  useQuery({
    queryKey: ["places", q],
    enabled: q.trim().length >= 2,
    staleTime: 3600_000,
    queryFn: async () => unwrap(await api.GET("/api/v1/safar/places/", { params: { query: { q } } })),
  });
export const useToday = (id: string) =>
  useQuery({
    queryKey: keys.of(id, "today"),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/today/", p(id))),
  });

/** One Jalali month, day by day. The previous month stays on screen while the next one loads. */
export const useCalendarMonth = (id: string, year: number, month: number) =>
  useQuery({
    queryKey: keys.of(id, "calendar", `${year}-${month}`),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/calendar/", { params: { path: { circle_id: id }, query: { year, month } } })),
    placeholderData: keepPreviousData,
  });

export function useCalendarActions(id: string) {
  const done = useInvalidateCircle(id);
  const add = useMutation({
    mutationFn: async (body: { on: string; title: string; note: string }) =>
      unwrap(await api.POST("/api/v1/circles/{circle_id}/calendar/notes/", { ...p(id), body })),
    onSuccess: done,
  });
  const remove = useMutation({
    mutationFn: async (note: string) => unwrap(await api.DELETE("/api/v1/circles/{circle_id}/calendar/notes/{id}/", { params: { path: { circle_id: id, id: note } } })),
    onSuccess: done,
  });
  return { add, remove };
}

/** Separate query: a slow weather provider never delays the rest of the page. */
export const useWeather = () =>
  useQuery({
    queryKey: ["weather"],
    staleTime: 15 * 60_000,
    queryFn: async () => unwrap(await api.GET("/api/v1/emrooz/weather/", {})),
  });

export const usePacking = (id: string, trip: string) => useChild<Packing>(id, trip, "packing");
export const useReservations = (id: string, trip: string) => useChild<Reservation>(id, trip, "reservations");

export function useShareReservation(id: string, trip: string) {
  const done = useInvalidateCircle(id); // creates a ledger expense: balances, summary, expenses all change
  return useMutation({
    mutationFn: async (item: string) =>
      unwrap(await api.POST("/api/v1/circles/{circle_id}/trips/{trip_id}/reservations/{id}/share-cost/", itemPath(id, trip, item))),
    onSuccess: done,
  });
}

export const usePolls = (id: string, trip: string) =>
  useQuery({ queryKey: keys.of(id, "trip", [trip, "polls"]), queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/trips/{trip_id}/polls/", tp(id, trip))) });

export function usePollActions(id: string, trip: string) {
  const done = useInvalidateCircle(id);
  const create = useMutation({
    mutationFn: async (body: { question: string; options: string[]; multiple: boolean }) =>
      unwrap(await api.POST("/api/v1/circles/{circle_id}/trips/{trip_id}/polls/", { ...tp(id, trip), body })),
    onSuccess: done,
  });
  const vote = useMutation({
    mutationFn: async ({ poll, option_ids }: { poll: string; option_ids: string[] }) =>
      unwrap(await api.POST("/api/v1/circles/{circle_id}/trips/{trip_id}/polls/{id}/vote/", { ...itemPath(id, trip, poll), body: { option_ids } })),
    onSuccess: done,
  });
  const close = useMutation({
    mutationFn: async (poll: string) => unwrap(await api.POST("/api/v1/circles/{circle_id}/trips/{trip_id}/polls/{id}/close/", itemPath(id, trip, poll))),
    onSuccess: done,
  });
  const remove = useMutation({
    mutationFn: async (poll: string) => unwrap(await api.DELETE("/api/v1/circles/{circle_id}/trips/{trip_id}/polls/{id}/", itemPath(id, trip, poll))),
    onSuccess: done,
  });
  return { create, vote, close, remove };
}

export function useChangeRole(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ member_id, role }: { member_id: string; role: NonNullable<Member["role"]> }) =>
      unwrap(await api.PATCH("/api/v1/circles/{circle_id}/members/{member_id}/", { params: { path: { circle_id: id, member_id } }, body: { role } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.circle(id) }),
  });
}

// --- Ashpazi -----------------------------------------------------------------------------------
export const useIngredients = () =>
  useQuery({ queryKey: ["ingredients"], staleTime: 5 * 60_000, queryFn: async () => unwrap(await api.GET("/api/v1/ashpazi/ingredients/", {})) });

export const useRecipes = (id: string, filters: { q?: string; max_per_serving?: number } = {}) =>
  useQuery({
    queryKey: keys.of(id, "recipes", filters),
    placeholderData: (prev) => prev, // keep the list on screen while typing in the search box
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/recipes/", { params: { path: { circle_id: id }, query: filters } })),
  });

export const useRecipe = (id: string, recipe: string, servings: number) =>
  useQuery({
    queryKey: keys.of(id, "recipe", [recipe, servings]),
    placeholderData: (prev) => prev,
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/recipes/{id}/", { params: { path: { circle_id: id, id: recipe }, query: { servings } } })),
  });

export function useRecipeActions(id: string) {
  const done = useInvalidateCircle(id);
  const save = useMutation({
    mutationFn: async ({ recipe, body }: { recipe?: string; body: RecipeIn }) =>
      recipe
        ? unwrap(await api.PUT("/api/v1/circles/{circle_id}/recipes/{id}/", { params: { path: { circle_id: id, id: recipe } }, body }))
        : unwrap(await api.POST("/api/v1/circles/{circle_id}/recipes/", { ...p(id), body })),
    onSuccess: done,
  });
  const remove = useMutation({
    mutationFn: async (recipe: string) => unwrap(await api.DELETE("/api/v1/circles/{circle_id}/recipes/{id}/", { params: { path: { circle_id: id, id: recipe } } })),
    onSuccess: done,
  });
  return { save, remove };
}

/** Is reading recipes from the web switched on for this server (and can it search by name)? */
export const useImportCapabilities = (id: string) =>
  useQuery({
    queryKey: keys.of(id, "import-caps"),
    staleTime: 10 * 60_000,
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/recipe-imports/", p(id))),
  });

export const useStartImport = (id: string) =>
  useMutation({
    mutationFn: async (body: { query?: string; url?: string }) =>
      unwrap(await api.POST("/api/v1/circles/{circle_id}/recipe-imports/", { ...p(id), body: { query: "", url: "", ...body } })),
  });

/** Poll one web lookup until it is no longer pending (it runs in a Celery worker). */
export const useImportJob = (id: string, job?: string) =>
  useQuery({
    queryKey: keys.of(id, "import", job),
    enabled: !!job,
    refetchInterval: (q) => (q.state.data?.status === "pending" ? 1500 : false),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/recipe-imports/{id}/", { params: { path: { circle_id: id, id: job! } } })),
  });

export const useMealPlan = (id: string, start: string, end: string) =>
  useQuery({
    queryKey: keys.of(id, "plan", [start, end]),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/meal-plan/", { params: { path: { circle_id: id }, query: { start, end } } })),
  });

export function usePlanActions(id: string) {
  const done = useInvalidateCircle(id); // plan -> shopping list + week total
  const put = useMutation({
    mutationFn: async (body: { day: string; meal: "lunch" | "dinner"; recipe: string; servings: number }) =>
      unwrap(await api.PUT("/api/v1/circles/{circle_id}/meal-plan/", { ...p(id), body })),
    onSuccess: done,
  });
  const remove = useMutation({
    mutationFn: async (entry: string) => unwrap(await api.DELETE("/api/v1/circles/{circle_id}/meal-plan/{id}/", { params: { path: { circle_id: id, id: entry } } })),
    onSuccess: done,
  });
  const cooked = useMutation({
    mutationFn: async (entry: string) => unwrap(await api.POST("/api/v1/circles/{circle_id}/meal-plan/{id}/cooked/", { params: { path: { circle_id: id, id: entry } } })),
    onSuccess: done, // the pantry shrank: stock, matches, today's suggestion
  });
  return { put, remove, cooked };
}

export const useShopping = (id: string, start: string, end: string) =>
  useQuery({
    queryKey: keys.of(id, "shopping", [start, end]),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/shopping/", { params: { path: { circle_id: id }, query: { start, end } } })),
  });

export function useBuyGroceries(id: string) {
  const done = useInvalidateCircle(id); // creates a ledger expense: balances, expenses, summary change too
  return useMutation({
    mutationFn: async (body: { start: string; end: string; amount?: number | null }) => unwrap(await api.POST("/api/v1/circles/{circle_id}/shopping/", { ...p(id), body })),
    onSuccess: done,
  });
}

export const usePantry = (id: string, scope: "mine" | "circle") =>
  useQuery({
    queryKey: keys.of(id, "pantry", scope),
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/pantry/", { params: { path: { circle_id: id }, query: { scope } } })),
  });

/** "What can we make?" - recomputed on the server so quantities, expiry and prices stay consistent. */
export const useMatches = (id: string, scope: "mine" | "circle", servings?: number) =>
  useQuery({
    queryKey: keys.of(id, "matches", [scope, servings]), // no placeholderData: never show another scope's results as current
    queryFn: async () => unwrap(await api.GET("/api/v1/circles/{circle_id}/what-can-i-make/", { params: { path: { circle_id: id }, query: { scope, servings } } })),
  });

export function usePantryActions(id: string) {
  const done = useInvalidateCircle(id); // matches and the shopping list both depend on the pantry
  const put = useMutation({
    mutationFn: async (body: { ingredient: string; qty: number; expires_on?: string | null; shared: boolean }) =>
      unwrap(await api.PUT("/api/v1/circles/{circle_id}/pantry/", { ...p(id), body })),
    onSuccess: done,
  });
  const remove = useMutation({
    mutationFn: async (item: string) => unwrap(await api.DELETE("/api/v1/circles/{circle_id}/pantry/{id}/", { params: { path: { circle_id: id, id: item } } })),
    onSuccess: done,
  });
  return { put, remove };
}
