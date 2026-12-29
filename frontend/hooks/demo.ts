import type { Plan, Meal } from "./useKitchen";
const dishes = [
  ["Oatmeal with berries", "Yogurt and banana"],
  ["Apple slices", "Fresh grapes"],
  ["Chickpea salad", "Turkey sandwich"],
  ["Cucumber sticks", "Orange slices"],
  ["Salmon with rice", "Chicken with potatoes"],
];
const ingredients = [
  ["Oats, berries", "Yogurt, banana"],
  ["Apple", "Grapes"],
  ["Cooked chickpeas, cucumber", "Cooked turkey, bread"],
  ["Cucumber", "Orange"],
  ["Salmon, rice", "Chicken, potatoes"],
];
const slots = [
  "Breakfast",
  "Morning Snack",
  "Lunch",
  "Afternoon Snack",
  "Dinner",
];
export const sampleFoods = Array.from(
  new Set(ingredients.flat().flatMap((s) => s.split(", "))),
).map((name) => ({ name, quantity: "1 package" }));
export const samplePlan: Plan = {
  status: "complete",
  groceries: [
    "Blueberries",
    "Whole grain bread",
    "Carrots",
    "Pears",
    "Rolled oats",
    "Apples",
    "Brown rice",
    "Cucumbers",
  ],
  days: [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
  ].map((day, i) => ({
    day,
    meals: slots.map((slot, j): Meal => ({
      slot,
      name: dishes[j][i % 2],
      status: "draft",
      minutes: j === 4 ? 25 : 5,
      appliance:
        j === 4 ? "Stovetop" : j === 0 && i % 2 === 0 ? "Microwave" : "No cook",
      ingredients: ingredients[j][i % 2].split(", "),
      steps: [
        "Review ingredient labels and serving sizes.",
        "Follow the package directions for preparing each ingredient.",
        "Arrange the prepared ingredients on a clean plate.",
      ],
      safety:
        "Sample recipe for demonstration only. Do not use for resident care.",
    })),
  })),
};
