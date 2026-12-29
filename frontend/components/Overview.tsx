import {
  ArrowRight,
  CalendarDays,
  ScanLine,
  Package,
  ShoppingBasket,
  ChevronRight,
} from "lucide-react";
import type { Kitchen } from "@/hooks/useKitchen";
import { Button } from "./ui/button";
import { Panel } from "./shared";
import { MealList } from "./Meals";
export function Overview({ k }: { k: Kitchen }) {
  const meals = k.plan?.days.flatMap((d) => d.meals) ?? [];
  const count = meals.filter((m) => m.status === "draft").length;
  const remaining = (k.plan?.groceries.length ?? 0) - k.checked.length;
  return (
    <>
      <section className="hero">
        <div>
          <span className="eyebrow">
            <CalendarDays size={16} />
            Weekly meal planner
          </span>
          <h2>{k.plan ? "Your week, on a plate." : "Let’s plan your week."}</h2>
          <p>
            {k.plan
              ? count === meals.length
                ? "All meals and snacks are planned. Review the menu before serving."
                : `${count} of ${meals.length} meals and snacks planned. Arrange alternatives for the open spots.`
              : "Start with what’s in your kitchen. Turn available food into seven days of meal ideas."}
          </p>
          <Button onClick={() => k.go(k.plan ? "Meal plan" : "Inventory")}>
            {k.plan ? "View weekly plan" : "Review inventory"}
            <ArrowRight size={17} />
          </Button>
        </div>
      </section>
      <div className="overview">
        <Panel>
          <div className="bar">
            <h2>
              {k.plan ? k.plan.days[k.day].day + "’s menu" : "Get started"}
            </h2>
            {k.plan && (
              <button className="link" onClick={() => k.go("Meal plan")}>
                Full week <ArrowRight size={16} />
              </button>
            )}
          </div>
          {k.plan ? (
            <MealList k={k} />
          ) : (
            <>
              <button className="meal" onClick={() => k.go("Scan")}>
                <span className="tile tone0">
                  <ScanLine />
                </span>
                <span className="mealtext">
                  <strong>Scan your groceries</strong>
                  <small>Use your camera or upload photos</small>
                </span>
                <ChevronRight />
              </button>
              <button className="meal" onClick={() => k.go("Inventory")}>
                <span className="tile tone1">
                  <Package />
                </span>
                <span className="mealtext">
                  <strong>Set up your inventory</strong>
                  <small>Check food names, servings and dietary needs</small>
                </span>
                <ChevronRight />
              </button>
            </>
          )}
        </Panel>
        <Panel>
          <h2>Kitchen at a glance</h2>
          <button className="stat" onClick={() => k.go("Inventory")}>
            <span className="tile tone1">
              <Package />
            </span>
            <span>
              Inventory<small>{k.foods.length} available</small>
            </span>
            <ChevronRight />
          </button>
          <button className="stat" onClick={() => k.go("Groceries")}>
            <span className="tile tone0">
              <ShoppingBasket />
            </span>
            <span>
              Shopping list<small>{remaining} remaining</small>
            </span>
            <ChevronRight />
          </button>
          <Button
            variant="outline"
            className="w-full mt-5"
            onClick={() => k.go("Scan")}
          >
            <ScanLine size={18} />
            Scan food
          </Button>
        </Panel>
      </div>
    </>
  );
}
