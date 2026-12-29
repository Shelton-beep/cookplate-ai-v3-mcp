import { useRef } from "react";
import {
  Camera,
  Upload,
  Trash2,
  Plus,
  CalendarDays,
  ShoppingBasket,
  Check,
  ScanLine,
} from "lucide-react";
import type { Kitchen } from "@/hooks/useKitchen";
import { Panel, Pagination, Filter, useList } from "./shared";
import { Button } from "./ui/button";
export function Inventory({ k }: { k: Kitchen }) {
  const list = useList(k.foods, (x) => x.name);
  const invalid = k.foods.some((f) => !f.name.trim()) || k.foods.length > 100;
  function edit(index: number, key: "name" | "quantity", value: string) {
    k.setFoods((a) =>
      a.map((f, i) => (i === index ? { ...f, [key]: value } : f)),
    );
  }
  return (
    <fieldset disabled={!!k.busy||k.readOnly} className="split">
      <Panel>
        <div className="bar">
          <h2>
            Available food <small>{k.foods.length}</small>
          </h2>
          <button className="link" onClick={() => k.go("Scan")}>
            <ScanLine size={18} />
            Scan food
          </button>
        </div>
        <p>
          Check names and remove anything out of stock. Quantities are optional
          and aren’t tracked during planning.
        </p>
        <Filter list={list} label="Search inventory" />
        {k.foods.length > 0 ? (
          <>
            <div className="foodrow labels">
              <small>Food name</small>
              <small>Quantity</small>
            </div>
            {list.rows.map(({ item, index }) => (
              <div key={index} className="foodrow">
                <input
                  aria-label={"Food name " + (index + 1)}
                  maxLength={150}
                  placeholder="Food name"
                  value={item.name}
                  onChange={(e) => edit(index, "name", e.target.value)}
                />
                <input
                  aria-label={"Quantity " + (index + 1)}
                  maxLength={100}
                  placeholder="Optional"
                  value={item.quantity}
                  onChange={(e) => edit(index, "quantity", e.target.value)}
                />
                <button
                  aria-label={"Remove " + (item.name || "item")}
                  onClick={() => {
                    list.setPage(
                      Math.max(
                        1,
                        Math.min(
                          list.page,
                          Math.ceil((list.total - 1) / list.size),
                        ),
                      ),
                    );
                    list.removeIndex(index);
                    k.setFoods((a) => a.filter((_, i) => i !== index));
                  }}
                >
                  <Trash2 size={17} />
                </button>
              </div>
            ))}
            <Pagination list={list} label="Inventory pages" />
          </>
        ) : (
          <p>Add your first item below or scan a photo.</p>
        )}
        {invalid && (
          <p role="alert" className="warning">
            {k.foods.length > 100
              ? "Remove items to stay within 100 foods."
              : "Fill in every food name before saving."}
          </p>
        )}
        <div className="actions">
          <Button
            variant="outline"
            disabled={k.foods.length >= 100}
            onClick={() => {
              list.search("");
              k.setFoods((a) => [{ name: "", quantity: "" }, ...a]);
            }}
          >
            <Plus size={16} />
            Add food
          </Button>
          <Button disabled={invalid} onClick={k.saveInventory}>
            Save inventory
          </Button>
        </div>
      </Panel>
      <Panel>
        <h2>Plan preferences</h2>
        <label>
          Servings per meal
          <input
            type="number"
            min={1}
            max={12}
            value={k.servings || ""}
            onChange={(e) => k.setServings(Number(e.target.value))}
          />
        </label>
        <label>
          Allergies & dietary restrictions
          <textarea
            rows={4}
            maxLength={1000}
            value={k.restrictions}
            placeholder="Enter care team guidance"
            onChange={(e) => k.setRestrictions(e.target.value)}
          />
        </label>
        <p>
          Confirm restrictions each time you plan. Leave out personal
          information.
        </p>
        <Button
          className="w-full"
          disabled={
            invalid ||
            !k.foods.length ||
            !Number.isInteger(k.servings) ||
            k.servings < 1 ||
            k.servings > 12
          }
          onClick={k.generate}
        >
          <CalendarDays size={17} />
          {k.phase ? "Planning…" : "Generate 7-day plan"}
        </Button>
      </Panel>
    </fieldset>
  );
}
export function Groceries({ k }: { k: Kitchen }) {
  const items = k.plan?.groceries ?? [];
  const list = useList(items, (x) => x);
  return (
    <div className="split">
      <Panel>
        <div className="bar">
          <h2>Shopping list</h2>
          <small>
            {k.checked.length} of {items.length} checked
          </small>
        </div>
        {items.length ? (
          <>
            <Filter label="Search groceries" list={list} />
            {list.rows.map(({ item, index }) => {
              const done = k.checked.includes(item);
              return (
                <button
                  className="grocery"
                  key={index}
                  aria-pressed={done}
                  onClick={() =>
                    k.setChecked((a) =>
                      done ? a.filter((x) => x !== item) : [...a, item],
                    )
                  }
                >
                  <span>{done && <Check size={16} />}</span>
                  {item}
                </button>
              );
            })}
            <Pagination label="Shopping list pages" list={list} />
          </>
        ) : (
          <p>
            {k.plan
              ? "No additional groceries suggested."
              : "Generate a meal plan to see grocery suggestions."}
          </p>
        )}
      </Panel>
      <Panel>
        <ShoppingBasket className="mb-3" />
        <h2>After shopping</h2>
        <p>
          These are suggestions for future meals. Add purchased items to
          inventory before generating a new plan.
        </p>
        <Button onClick={() => k.go("Inventory")}>Open inventory</Button>
      </Panel>
    </div>
  );
}
export function Scan({ k }: { k: Kitchen }) {
  const picker = useRef<HTMLInputElement>(null),
    camera = useRef<HTMLInputElement>(null);
  const invalid =
    k.files.length > 6 || k.files.some((f) => f.size > 8 * 1024 * 1024);
  return (
    <Panel className="scan">
      <div className="drop">
        <Camera size={38} />
        <h2>Photograph your food</h2>
        <p>
          Use clear photos of packages or groceries. Keep people and personal
          details out of frame.
        </p>
        {[camera, picker].map((ref, i) => (
          <input
            key={i}
            hidden
            type="file"
            ref={ref}
            accept="image/*"
            capture={i === 0 ? "environment" : undefined}
            multiple={i === 1}
            onChange={(e) => {
              k.setFiles(Array.from(e.target.files ?? []));
              e.target.value = "";
            }}
          />
        ))}
        <div className="actions">
          <Button disabled={!!k.busy} onClick={() => camera.current?.click()}>
            <Camera size={17} />
            Take photo
          </Button>
          <Button
            variant="outline"
            disabled={!!k.busy}
            onClick={() => picker.current?.click()}
          >
            <Upload size={17} />
            Upload photos
          </Button>
        </div>
      </div>
      <p className={invalid ? "warning" : ""}>Up to 6 images, 8 MB each</p>
      {k.files.map((f, i) => (
        <div className="bar" key={i}>
          {f.name}
          <button
            aria-label={"Remove " + f.name}
            disabled={!!k.busy}
            onClick={() => k.setFiles((a) => a.filter((_, j) => j !== i))}
          >
            <Trash2 size={18} />
          </button>
        </div>
      ))}
      <div className="actions">
        <Button
          disabled={!k.files.length || invalid || !!k.busy}
          onClick={k.scan}
        >
          Identify foods
        </Button>
        <button className="link" onClick={() => k.go("Inventory")}>
          Enter manually
        </button>
      </div>
    </Panel>
  );
}
