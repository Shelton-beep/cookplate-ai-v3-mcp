"use client";
import { useEffect, useState } from "react";
import {
  LayoutGrid,
  CalendarDays,
  ShoppingBasket,
  Package,
  ScanLine,
  ChefHat,
  LoaderCircle,
  X,
  AlertCircle,
} from "lucide-react";
import { useKitchen, type Kitchen } from "@/hooks/useKitchen";
import { Access, type Space } from "@/components/Access";
import { Overview } from "@/components/Overview";
import { Scan, Inventory, Groceries } from "@/components/Lists";
import { Week, RecipeDialog } from "@/components/Meals";
import { PlanningProgress } from "@/components/PlanningProgress";
import { Button } from "@/components/ui/button";

const screens = {
  Home: { title: "Kitchen overview", icon: LayoutGrid, view: Overview },
  Inventory: { title: "Inventory", icon: Package, view: Inventory },
  Scan: { title: "Scan food", icon: ScanLine, view: Scan },
  "Meal plan": { title: "Weekly meal plan", icon: CalendarDays, view: Week },
  Groceries: { title: "Groceries", icon: ShoppingBasket, view: Groceries },
};
function Header({ k }: { k: Kitchen }) {
  return (
    <header>
      <div className="wrap top">
        <button className="brand" onClick={() => k.go("Home")}>
          <span>
            <ChefHat size={24} />
          </span>
          CookPlate<em>AI</em>
        </button>
        <nav aria-label="Kitchen">
          {(Object.keys(screens) as (keyof typeof screens)[]).map((tab) => {
            const Icon = screens[tab].icon;
            return (
              <button
                key={tab}
                aria-current={tab === k.tab ? "page" : undefined}
                onClick={() => k.go(tab)}
              >
                <Icon size={18} />
                {tab}
              </button>
            );
          })}
        </nav>
        <button className="quick" onClick={() => k.go("Scan")}>
          <ScanLine size={17} />
          Scan food
        </button>
      </div>
    </header>
  );
}
function Notices({ k }: { k: Kitchen }) {
  return (
    <>
      {k.phase && (
        <PlanningProgress
          phase={k.phase}
          other={k.job?.matches === false}
          reconnecting={k.reconnecting}
        />
      )}
      {k.restoreError && (
        <div role="alert" className="warning">
          {k.restoreError}{" "}
          <Button disabled={!!k.phase} onClick={() => k.reload((n) => n + 1)}>
            Try again
          </Button>
        </div>
      )}
      {k.previousPlan && k.plan && (
        <p className="warning" role="status">
          Showing your previous plan. It may not reflect your latest
          preferences.
        </p>
      )}
      {k.error && !k.recipe && (
        <div role="alert" className="warning bar">
          <AlertCircle size={18} />
          {k.error}
          <button aria-label="Dismiss" onClick={() => k.setError("")}>
            <X size={18} />
          </button>
        </div>
      )}
      {k.notice && (
        <p className="notice" role="status">
          {k.notice}
        </p>
      )}
      {(k.loading || (k.busy && !k.phase)) && (
        <div className="notice" role="status">
          <LoaderCircle size={18} className="motion-safe:animate-spin" />
          {k.loading ? "Loading your saved kitchen…" : k.busy}
        </div>
      )}
    </>
  );
}
export default function Home() {
  return <Access>{(space) => <KitchenScreen space={space} />}</Access>;
}
function KitchenScreen({ space }: { space: Space }) {
  const k = useKitchen(space);
  const [date, setDate] = useState("");
  useEffect(
    () =>
      setDate(
        new Date().toLocaleDateString("en-US", {
          weekday: "long",
          month: "long",
          day: "numeric",
        }),
      ),
    [],
  );
  const { title, view: Screen } = screens[k.tab];
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <Header k={k} />
      <main className="wrap" id="main">
        <div className="title">
          <h1>{title}</h1>
          <span>{date}</span>
        </div>
        <Notices k={k} />
        {k.readOnly && k.tab === "Scan" && (
          <p className="notice">
            Photo scanning is available to signed-in kitchen editors.
          </p>
        )}
        {k.loading ? (
          <div className="skeleton motion-safe:animate-pulse" />
        ) : (
          (k.ready || (k.plan && k.tab === "Meal plan")) &&
          !(k.readOnly && k.tab === "Scan") && <Screen k={k} />
        )}
        <footer>
          CookPlate provides meal ideas, not medical advice. Keep personal
          health information out of your kitchen workspace.
        </footer>
      </main>
      {k.recipe && <RecipeDialog meal={k.recipe} k={k} />}
    </>
  );
}
