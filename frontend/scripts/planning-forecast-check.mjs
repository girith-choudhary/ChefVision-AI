import assert from "node:assert/strict";
import { createServer } from "vite";

const server = await createServer({
  appType: "custom",
  logLevel: "silent",
  optimizeDeps: { noDiscovery: true },
  server: { hmr: false, middlewareMode: true },
});

try {
  const planning = await server.ssrLoadModule("/src/lib/planning.ts");
  const recipes = [
    {
      id: "recipe-1",
      name: "Tomato Plate",
      category: "Test",
      ingredients: [{ name: "Tomato", qtyPerServing: 2, unit: "kg" }],
    },
  ];
  const events = [
    {
      id: "past-1",
      name: "Past Event",
      date: "2026-11-23",
      guests: 10,
      notes: "",
      recipes: [{ recipeId: "recipe-1", servings: 10 }],
    },
    {
      id: "future-1",
      name: "Future Event",
      date: "2026-12-02",
      guests: 100,
      notes: "",
      recipes: [{ recipeId: "recipe-1", servings: 100 }],
    },
  ];

  const forecast = planning.computeHistoricalEventForecast(events, recipes, "2026-11-30", 28, 7);
  assert.equal(forecast.historicalEventCount, 1);
  assert.equal(forecast.requirements.length, 1);
  assert.equal(forecast.requirements[0].qty, 5);
  assert.equal(planning.addForecastBaseline([], forecast.requirements)[0].qty, 5);

  const planned = planning.computeRequirements([events[1]], recipes);
  const combined = planning.addForecastBaseline(planned, forecast.requirements);
  assert.equal(combined[0].qty, 205);
  assert.equal(combined[0].forecastQty, 5);

  const combinedOrder = planning.buildReorderLines(
    [{ ...combined[0], onHand: 0, shortage: combined[0].qty, status: "missing", inventoryUnit: null }],
    10,
  );
  assert.equal(combinedOrder[0].qty, 226);
  assert.match(combinedOrder[0].reason, /5 kg historical forecast baseline/);

  const unchanged = planning.buildReorderLines(
    [{ ...planned[0], onHand: 0, shortage: planned[0].qty, status: "missing", inventoryUnit: null }],
    10,
  );
  assert.equal(unchanged[0].qty, 220);
  assert.doesNotMatch(unchanged[0].reason, /forecast/i);

  console.log("Forecast planning checks passed.");
} finally {
  await server.close();
}
