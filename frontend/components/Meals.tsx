import { useEffect, useRef } from "react";
import {
  Sunrise,
  Apple,
  Sun,
  Moon,
  Cherry,
  Clock,
  ChevronRight,
  ThumbsUp,
  ThumbsDown,
  X,
  ShieldCheck,
  CalendarDays,
} from "lucide-react";
import type { Kitchen, Meal } from "@/hooks/useKitchen";
import { Button } from "./ui/button";
import { Panel } from "./shared";
const icons = [Sunrise, Apple, Sun, Cherry, Moon];
export function MealList({ k }: { k: Kitchen }) {
  const day = k.plan?.days[k.day];
  if (!day) return null;
  return (
    <>
      {day.meals.map((meal, i) => {
        const Icon = icons[i] ?? Sun;
        const content = (
          <>
            <span className={"tile tone" + i}>
              <Icon size={21} />
            </span>
            <span className="mealtext">
              <small>{meal.slot}</small>
              <strong>
                {meal.status === "draft" ? meal.name : "Review food and replan"}
              </strong>
            </span>
          </>
        );
        return meal.status === "draft" ? (
          <button
            className="meal"
            key={meal.slot}
            onClick={() => k.setRecipe(meal)}
          >
            {content}
            <span className="meta">
              <Clock size={15} />
              {meal.minutes} min · {meal.appliance}
            </span>
            <ChevronRight size={18} />
          </button>
        ) : (
          <button className="meal gapmeal" key={meal.slot}
            disabled={!!k.busy} onClick={() => k.go("Inventory")}>
            {content}
            <ChevronRight size={18} />
          </button>
        );
      })}
    </>
  );
}
export function Week({ k }: { k: Kitchen }) {
  if (!k.plan)
    return k.phase ? null : (
      <Panel className="empty">
        <CalendarDays />
        <h2>Plan your week</h2>
        <p>Confirm your available food and dietary needs to get started.</p>
        <Button onClick={() => k.go("Inventory")}>Review inventory</Button>
      </Panel>
    );
  const day = k.plan.days[k.day];
  return (
    <div className="split">
      <Panel>
        <div className="days" role="group" aria-label="Select day">
          {k.plan.days.map((d, i) => (
            <button
              aria-label={d.day}
              aria-pressed={i === k.day}
              key={d.day}
              onClick={() => k.setDay(i)}
            >
              {d.day.slice(0, 3)}
            </button>
          ))}
        </div>
        <div className="bar">
          <h2 aria-live="polite">{day.day}</h2>
          <small>
            {day.meals.filter((m) => m.status === "draft").length} of{" "}
            {day.meals.length} planned
          </small>
        </div>
        <MealList k={k} />
      </Panel>
      <Panel>
        <ShieldCheck className="mb-3" />
        <h2>Before serving</h2>
        <p>
          Review allergies, dietary needs and portions with the care team. Check
          supplies and follow safe cooking instructions.
        </p>
        {k.plan.status === "partial" && (
          <p className="warning">
            No reviewed recipe fit the open slots. Check your food list and generate again, or arrange a suitable meal or snack.
          </p>
        )}
        <Button variant="outline" onClick={() => k.go("Inventory")}>
          Review inventory
        </Button>
      </Panel>
    </div>
  );
}
export function RecipeDialog({ meal, k }: { meal: Meal; k: Kitchen }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={() => k.setRecipe(null)}
      aria-labelledby="recipe-title"
    >
      <div className="bar">
        <span className="eyebrow">{meal.slot}</span>
        <button aria-label="Close recipe" onClick={() => k.setRecipe(null)}>
          <X />
        </button>
      </div>
      <h2 id="recipe-title">{meal.name}</h2>
      <p className="meta">
        <Clock size={16} />
        {meal.minutes} min · {meal.appliance}
      </p>
      <h3>Ingredients</h3>
      <ul>
        {meal.ingredients.map((x, i) => (
          <li key={i}>{x}</li>
        ))}
      </ul>
      <h3>Instructions</h3>
      <ol>
        {meal.steps.map((x, i) => (
          <li key={i}>{x}</li>
        ))}
      </ol>
      <p className="warning">
        <b>Food safety</b> {meal.safety}
      </p>
      {k.error && <p role="alert">{k.error}</p>}
      <div className="actions">
        <Button disabled={k.readOnly} onClick={() => k.rate(true)}>
          <ThumbsUp size={16} />
          Like recipe
        </Button>
        <Button disabled={k.readOnly} variant="outline" onClick={() => k.rate(false)}>
          <ThumbsDown size={16} />
          Dislike recipe
        </Button>
      </div>
    </dialog>
  );
}
