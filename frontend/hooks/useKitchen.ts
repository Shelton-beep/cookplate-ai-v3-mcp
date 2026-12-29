import { sampleFoods, samplePlan } from "./demo";
import type { Space } from "@/components/Access";
import { useEffect, useState, useRef } from "react";
export type Tab = "Home" | "Inventory" | "Scan" | "Meal plan" | "Groceries";
export type Food = { name: string; quantity: string };
export type Meal = {
  slot: string;
  name: string;
  appliance: string;
  minutes: number;
  ingredients: string[];
  steps: string[];
  safety: string;
  status: "draft" | "unplanned";
};
export type Plan = {
  id?: string;
  days: { day: string; meals: Meal[] }[];
  groceries: string[];
  status: "complete" | "partial" | "failed";
};
function url(path: string, space: string) {
  return (
    "/api/" +
    path +
    (path.includes("?") ? "&" : "?") +
    "space=" +
    encodeURIComponent(space)
  );
}
async function kitchenFetch(space: string, path: string, init: RequestInit) {
  if (space === "demo") throw Error();
  const response = await fetch(url(path, space), {
    ...init,
    headers: { ...init.headers, "X-CookPlate": "1" },
  });
  if ([401, 403].includes(response.status))
    window.dispatchEvent(new Event("cookplate-access"));
  return response;
}
async function loadSaved<T>(
  path: string,
  signal: AbortSignal,
  space: string,
): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    try {
      const response = await kitchenFetch(space, path, {
        signal,
        cache: "no-store",
      });
      if (!response.ok) throw Error();
      return await response.json();
    } catch (error) {
      if (signal.aborted || attempt >= 2) throw error;
      await new Promise((resolve) => setTimeout(resolve, 500 * (attempt + 1)));
    }
  }
}

export function useKitchen(workspace: Space) {
  const space = workspace.id,
    demo = space === "demo",
    readOnly = workspace.role === "viewer";
  const [tab, setTab] = useState<Tab>("Home"),
    [foods, setFoods] = useState<Food[]>([]),
    [plan, setPlan] = useState<Plan | null>(null),
    [day, setDay] = useState(0),
    [recipe, setRecipe] = useState<Meal | null>(null),
    [files, setFiles] = useState<File[]>([]),
    [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [servings, setServings] = useState(1),
    [restrictions, setRestrictions] = useState(""),
    [ready, setReady] = useState(false),
    [checked, setChecked] = useState<string[]>([]);
  const previousFoods = useRef<Food[] | null>(null);
  const [notice, setNotice] = useState("");
  const generating = useRef(false);
  const [job, setJob] = useState<{ job: string; matches: boolean } | null>(
    null,
  );
  const [phase, setPhase] = useState("");
  const [reconnecting, setReconnecting] = useState(false);
  type Progress = {
    job?: string;
    phase: string;
    result?: Plan;
    error?: number;
  };
  function follow(active: { job: string; matches: boolean }) {
    generating.current = true;
    setJob(active);
    setPhase("inventory");
    setBusy("Planning…");
  }
  function planningError(code: unknown) {
    return code === 422
      ? "Check available foods, servings and restrictions."
      : code === 504
        ? "Planning took too long. Please try again."
        : "Could not finish planning. Please try again.";
  }
  useEffect(() => {
    if (!job) return;
    const controller = new AbortController();
    const query = "?job=" + encodeURIComponent(job.job);
    const stream = new EventSource(url("plan/events" + query, space));
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    function stop() {
      stopped = true;
      stream.close();
      controller.abort();
      clearTimeout(timer);
    }
    function receive(data: Progress) {
      if (stopped) return;
      setReconnecting(false);
      if (!["done", "failed", "idle"].includes(data.phase)) {
        setPhase(data.phase);
        return;
      }
      stop();
      generating.current = false;
      setJob(null);
      setPhase("");
      setBusy("");
      if (!job!.matches) {
        setError(
          "The other plan has finished. You can now submit your changes.",
        );
      } else if (data.phase === "done" && data.result) {
        showPlan(data.result);
        setTab("Meal plan");
      } else {
        setError(
          data.phase === "idle"
            ? "Planning was interrupted. Refresh to check your saved plan."
            : planningError(data.error),
        );
      }
    }
    async function poll() {
      if (stopped) return;
      try {
        receive(
          await loadSaved<Progress>(
            "plan/status" + query,
            controller.signal,
            space,
          ),
        );
      } catch {
        if (!stopped) setReconnecting(true);
      }
      if (!stopped) timer = setTimeout(poll, 3000);
    }
    function fallback() {
      if (stopped) return;
      stream.close();
      clearTimeout(timer);
      setReconnecting(true);
      void poll();
    }
    stream.onmessage = (event) => {
      clearTimeout(timer);
      receive(JSON.parse(event.data));
      if (!stopped) timer = setTimeout(fallback, 20000);
    };
    stream.onerror = fallback;
    timer = setTimeout(fallback, 20000);
    return stop;
  }, [job]);
  const [loading, setLoading] = useState(true);
  const [loadAttempt, reload] = useState(0);
  const [restoreError, setRestoreError] = useState("");
  const [previousPlan, setPreviousPlan] = useState(false);
  function showPlan(result: Plan | null) {
    setDay(0);
    setRecipe(null);
    setChecked([]);
    if (result && (result.status === "failed" || !result.days.length)) {
      setError(
        "No meals could be planned. Check available foods and try again. Arrange suitable meals and snacks in the meantime.",
      );
      return;
    }
    setPreviousPlan(false);
    setPlan(result);
  }
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      if (demo) {
        previousFoods.current = sampleFoods;
        setFoods(sampleFoods);
        showPlan(samplePlan);
        setReady(true);
        setLoading(false);
        return;
      }
      setLoading(true);
      setRestoreError("");
      const active = await loadSaved<Progress>(
        "plan/status",
        signal,
        space,
      ).catch(() => null);
      if (signal.aborted) return;
      const [inventory, saved] = await Promise.allSettled([
        loadSaved<(Food & { available: boolean })[]>(
          "inventory",
          signal,
          space,
        ),
        loadSaved<Plan | null>("plans/latest", signal, space),
      ]);
      if (signal.aborted) return;
      if (inventory.status === "fulfilled") {
        const restored = inventory.value
          .filter((x) => x.available)
          .map(({ name, quantity }) => ({ name, quantity }));
        previousFoods.current = restored;
        setFoods(restored);
      }
      if (saved.status === "fulfilled") showPlan(saved.value);
      if (inventory.status === "rejected" || saved.status === "rejected") {
        setRestoreError("Some saved kitchen details could not be loaded.");
      } else {
        setReady(true);
      }
      if (active?.job) {
        setPreviousPlan(saved.status === "fulfilled" && !!saved.value);
        follow({ job: active.job, matches: true });
      }
      setLoading(false);
    }
    void load();
    return () => controller.abort();
  }, [loadAttempt]);
  async function saveInventory() {
    if (generating.current) return;
    generating.current = true;
    setBusy("Saving inventory…");
    setError("");
    try {
      const r = await kitchenFetch(space, "inventory", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ foods }),
      });
      if (!r.ok) throw Error("Inventory save failed");
      setNotice("Inventory saved.");
    } catch {
      setError("Could not save your food list. Please try again.");
    } finally {
      generating.current = false;
      setBusy("");
    }
  }
  async function rate(liked: boolean) {
    if (!plan?.id || !recipe) return;
    try {
      await call(
        "feedback",
        JSON.stringify({ plan_id: plan.id, meal_name: recipe.name, liked }),
        { "Content-Type": "application/json" },
      );
      setError("");
      setNotice("Rating saved.");
      setRecipe(null);
    } catch {
      setError("Could not save your rating. Please try again.");
    }
  }
  useEffect(() => {
    if (!ready) return;
    if (previousFoods.current !== null && previousFoods.current !== foods) {
      setPlan(null);
      setChecked([]);
      setRecipe(null);
      setDay(0);
    }
    previousFoods.current = foods;
  }, [foods, ready]);
  async function call(path: string, body: BodyInit, headers?: HeadersInit) {
    const r = await kitchenFetch(space, path, {
      method: "POST",
      body,
      headers,
    });
    if (!r.ok) throw r.status;
    return r.json();
  }
  async function scan() {
    setBusy("Identifying your food…");
    setError("");
    try {
      const f = new FormData();
      files.forEach((x) => f.append("files", x));
      const result = await call("scan", f);
      if (!result.foods.length) throw Error();
      setFoods((old) => [...result.foods, ...old]);
      setFiles([]);
      setTab("Inventory");
    } catch (e) {
      setError(
        e === 413
          ? "Choose photos under 8 MB each."
          : "Could not read the photos. Try a clearer photo or enter foods manually.",
      );
    } finally {
      setBusy("");
    }
  }
  async function generate() {
    if (generating.current) return;
    generating.current = true;
    setPreviousPlan(!!plan);
    setRecipe(null);
    setPhase("inventory");
    setBusy("Planning…");
    setError("");
    setNotice("");
    try {
      const active = await call(
        "plan?background=true",
        JSON.stringify({ foods, servings, restrictions }),
        { "Content-Type": "application/json" },
      );
      follow(active);
      window.scrollTo({ top: 0 });
    } catch (error) {
      generating.current = false;
      setBusy("");
      setPhase("");
      setError(planningError(error));
    }
  }

  useEffect(() => {
    if (!notice) return;
    const id = setTimeout(() => setNotice(""), 3500);
    return () => clearTimeout(id);
  }, [notice]);
  function go(next: Tab) {
    setRecipe(null);
    setTab(next);
    window.scrollTo(0, 0);
  }
  return {
    readOnly,
    demo,
    tab,
    go,
    foods,
    setFoods,
    plan,
    day,
    setDay,
    recipe,
    setRecipe,
    files,
    setFiles,
    busy,
    error,
    setError,
    servings,
    setServings,
    restrictions,
    setRestrictions,
    ready,
    checked,
    setChecked,
    phase,
    job,
    reconnecting,
    loading,
    restoreError,
    reload,
    previousPlan,
    saveInventory,
    rate,
    scan,
    generate,
    notice,
  };
}
export type Kitchen = ReturnType<typeof useKitchen>;
