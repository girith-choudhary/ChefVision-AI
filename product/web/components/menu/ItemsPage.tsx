"use client";

import { ArrowLeft } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useMemo, useState } from "react";
import MenuUpload from "./MenuUpload";
import { apiGet } from "@/lib/api";

type Recipe = {
  id: number;
  name: string;
  category: string | null;
  price: number;
};

type RecipeIngredient = {
  item_id: number;
  ingredient_name: string;
  quantity: number;
  base_unit: string;
  unit_cost: number;
};

type RecipeDetail = {
  ingredients: RecipeIngredient[];
  cost_per_portion: number;
  price: number;
  food_cost_percent: number | null;
  contribution_margin: number;
};

const PUSH = { type: "spring", duration: 0.42, bounce: 0 } as const;

const currency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-app-surface p-3">
      <p className="text-xs text-app-muted">{label}</p>
      <p className="mt-1 font-display text-lg font-semibold tabular-nums text-app-fg">
        {value}
      </p>
    </div>
  );
}

export default function ItemsPage() {
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [loading, setLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<RecipeDetail | null>(null);

  useEffect(() => {
    let cancelled = false;
    apiGet<Recipe[]>("/menu?active_only=true")
      .then((data) => {
        if (!cancelled) setRecipes(data);
      })
      .catch(() => {
        if (!cancelled) setRecipes([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  useEffect(() => {
    if (selectedId === null) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setDetail(null);
    apiGet<RecipeDetail>(`/menu/recipes/${selectedId}`)
      .then((data) => {
        if (!cancelled) setDetail(data);
      })
      .catch(() => {
        if (!cancelled) setDetail(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const sections = useMemo(() => {
    const groups = new Map<string, Recipe[]>();
    for (const recipe of recipes) {
      const name = recipe.category?.trim() || "Uncategorized";
      const items = groups.get(name);
      if (items) items.push(recipe);
      else groups.set(name, [recipe]);
    }
    return [...groups.entries()].map(([name, items]) => ({ name, items }));
  }, [recipes]);

  if (loading) return null;

  if (recipes.length === 0) {
    return <MenuUpload onUploaded={() => setReloadKey((key) => key + 1)} />;
  }

  const selectedRecipe = recipes.find((recipe) => recipe.id === selectedId) ?? null;

  return (
    <div className="flex flex-col gap-4">
      <div className="relative overflow-hidden rounded-lg">
        <AnimatePresence initial={false} mode="popLayout">
          {selectedRecipe ? (
            <motion.div
              key={selectedRecipe.id}
              animate={{ x: 0, opacity: 1 }}
              className="z-10 w-full bg-app-panel p-4 sm:p-6"
              exit={{ x: "100%", opacity: 0 }}
              initial={{ x: "100%", opacity: 0.6 }}
              transition={PUSH}
            >
              <div className="relative flex items-center">
                <button
                  type="button"
                  onClick={() => setSelectedId(null)}
                  className="inline-flex cursor-pointer items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-semibold text-app-muted transition-colors hover:bg-app-hover hover:text-app-fg"
                >
                  <ArrowLeft className="size-3.5" />
                  Items
                </button>
                <span className="pointer-events-none absolute inset-x-0 truncate px-20 text-center font-display text-sm font-semibold uppercase tracking-wide text-app-muted">
                  {selectedRecipe.name}
                </span>
              </div>

              {detail ? (
                <>
                  <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <Stat label="Price" value={currency.format(detail.price)} />
                    <Stat
                      label="Cost per portion"
                      value={currency.format(detail.cost_per_portion)}
                    />
                    <Stat
                      label="Food cost"
                      value={
                        detail.food_cost_percent === null
                          ? "—"
                          : `${detail.food_cost_percent.toFixed(1)}%`
                      }
                    />
                    <Stat
                      label="Margin"
                      value={currency.format(detail.contribution_margin)}
                    />
                  </div>

                  {detail.ingredients.length > 0 ? (
                    <div className="mt-4 overflow-hidden rounded-lg border border-app-border">
                      <table className="w-full text-sm">
                        <thead className="bg-app-surface text-left text-xs font-medium text-app-muted">
                          <tr>
                            <th className="border-b border-app-border py-2.5 pl-4 pr-4 font-medium">
                              Ingredient
                            </th>
                            <th className="border-b border-app-border py-2.5 pr-4 text-right font-medium">
                              Amount
                            </th>
                            <th className="border-b border-app-border py-2.5 pr-4 text-right font-medium">
                              Cost
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-app-border">
                          {detail.ingredients.map((ingredient) => (
                            <tr key={ingredient.item_id}>
                              <td className="py-2.5 pl-4 pr-4 text-app-fg">
                                {ingredient.ingredient_name}
                              </td>
                              <td className="py-2.5 pr-4 text-right text-app-muted">
                                {ingredient.quantity} {ingredient.base_unit}
                              </td>
                              <td className="py-2.5 pr-4 text-right tabular-nums text-app-fg">
                                {currency.format(
                                  ingredient.quantity * ingredient.unit_cost,
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : null}
                </>
              ) : null}
            </motion.div>
          ) : (
            <motion.div
              key="menu-items-list"
              animate={{ x: 0, opacity: 1 }}
              className="w-full"
              exit={{ x: "-25%", opacity: 0 }}
              initial={{ x: "-25%", opacity: 0 }}
              transition={PUSH}
            >
              <div className="px-4 py-2 sm:px-6">
                {sections.map((section) => (
                  <section className="py-5" key={section.name}>
                    <h2 className="font-display text-xs font-semibold uppercase tracking-[0.18em] text-app-subtle">
                      {section.name}
                    </h2>
                    <ul className="mt-3 space-y-1">
                      {section.items.map((recipe) => (
                        <li key={recipe.id}>
                          <button
                            className="w-full py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-app-ring"
                            onClick={() => setSelectedId(recipe.id)}
                            type="button"
                          >
                            <span className="flex items-baseline gap-2">
                              <span className="font-display text-sm font-medium text-app-fg">
                                {recipe.name}
                              </span>
                              <span className="h-px flex-1 border-b border-dotted border-app-border" />
                              <span className="shrink-0 text-sm font-semibold tabular-nums text-app-fg">
                                {currency.format(recipe.price)}
                              </span>
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </section>
                ))}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
