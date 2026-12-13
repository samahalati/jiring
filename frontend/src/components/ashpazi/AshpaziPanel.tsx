"use client";
import { useState } from "react";
import { type Member } from "@/lib/api/hooks";
import { addDays, eachDay, todayIso } from "@/lib/jdate";
import { can } from "@/lib/rbac";
import { PantryView } from "./PantryView";
import { PlanView } from "./PlanView";
import { PricesView } from "./PricesView";
import { RecipesView } from "./RecipesView";

const VIEWS = [{ id: "pantry", label: "آشپزخانه" }, { id: "recipes", label: "غذاها" }, { id: "plan", label: "برنامه و خرید" }, { id: "prices", label: "قیمت‌ها" }] as const;

export function AshpaziPanel({ circleId, members }: { circleId: string; members: Member[] }) {
  const [view, setView] = useState<(typeof VIEWS)[number]["id"]>("pantry");
  const canEdit = can(members.find((m) => m.is_me)?.role, "member");
  const start = todayIso();
  const days = eachDay(start, addDays(start, 6));
  return (
    <section className="grid gap-4">
      <div className="flex flex-wrap gap-2" role="group" aria-label="بخش آشپزی">
        {VIEWS.map((v) => <button key={v.id} aria-pressed={view === v.id} onClick={() => setView(v.id)} className="surface rounded-full px-4 py-2 text-sm font-semibold transition active:scale-95 aria-pressed:bg-ink aria-pressed:text-white">{v.label}</button>)}
      </div>
      {view === "pantry" && <PantryView circleId={circleId} members={members} canEdit={canEdit} days={days} />}
      {view === "recipes" && <RecipesView circleId={circleId} canEdit={canEdit} days={days} />}
      {view === "plan" && <PlanView circleId={circleId} canEdit={canEdit} />}
      {view === "prices" && <PricesView />}
    </section>
  );
}
