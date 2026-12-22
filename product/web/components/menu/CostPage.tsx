"use client";

import { useEffect, useState } from "react";
import Bar from "@/components/charts/bar";
import BarChart from "@/components/charts/bar-chart";
import { BarXAxis } from "@/components/charts/bar-x-axis";
import { BarYAxis } from "@/components/charts/bar-y-axis";
import { ChartTooltip } from "@/components/charts/tooltip/chart-tooltip";
import MenuUpload from "./MenuUpload";
import { apiGet } from "@/lib/api";

type RecipeCost = {
  id: number;
  name: string;
  price: number;
  cost_per_portion: number;
  food_cost_percent: number | null;
  contribution_margin: number;
};

const currency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

function marginPercent(cost: RecipeCost): number | null {
  if (cost.price <= 0) return null;
  return (cost.contribution_margin / cost.price) * 100;
}

function average(values: number[]): number | null {
  if (values.length === 0) return null;
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <article className="rounded-xl border border-app-border bg-app-panel p-4">
      <p className="text-xs text-app-muted">{label}</p>
      <p className="mt-1 font-display text-xl font-semibold tabular-nums text-app-fg">
        {value}
      </p>
    </article>
  );
}

export default function CostPage() {
  const [costs, setCosts] = useState<RecipeCost[]>([]);
  const [loading, setLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    apiGet<RecipeCost[]>("/menu")
      .then((data) => {
        if (!cancelled) setCosts(data);
      })
      .catch(() => {
        if (!cancelled) setCosts([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  if (loading) return null;

  if (costs.length === 0) {
    return <MenuUpload onUploaded={() => setReloadKey((key) => key + 1)} />;
  }

  const margins = costs.flatMap((cost) => {
    const margin = marginPercent(cost);
    return margin === null
      ? []
      : [{ name: cost.name, margin: Number(margin.toFixed(1)) }];
  });
  const avgFoodCost = average(
    costs.flatMap((cost) =>
      cost.food_cost_percent === null ? [] : [cost.food_cost_percent],
    ),
  );
  const avgMargin = average(
    costs.flatMap((cost) => {
      const margin = marginPercent(cost);
      return margin === null ? [] : [margin];
    }),
  );
  const avgPortionCost = average(costs.map((cost) => cost.cost_per_portion));

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Stat label="Menu items" value={String(costs.length)} />
        <Stat
          label="Avg cost per portion"
          value={
            avgPortionCost === null ? "—" : currency.format(avgPortionCost)
          }
        />
        <Stat
          label="Avg food cost"
          value={avgFoodCost === null ? "—" : `${avgFoodCost.toFixed(1)}%`}
        />
        <Stat
          label="Avg margin"
          value={avgMargin === null ? "—" : `${avgMargin.toFixed(1)}%`}
        />
      </div>

      {margins.length > 0 ? (
        <section className="rounded-xl border border-app-border bg-app-panel p-4 sm:p-5">
          <div className="min-w-0">
            <h2 className="font-display text-base font-semibold tracking-tight text-app-fg">
              Margin by dish
            </h2>
            <p className="mt-1 text-xs text-app-muted">
              Gross margin percentage after current ingredient costs.
            </p>
          </div>
          <BarChart
            aspectRatio="16 / 8"
            className="mt-4"
            data={margins}
            margin={{ top: 24, right: 24, bottom: 24, left: 24 }}
          >
            <Bar
              dataKey="margin"
              fill="var(--chart-1)"
              lineCap="round"
              showValue
              valueLabelFormatter={(value) => `${value.toFixed(1)}%`}
            />
            <BarXAxis />
            <BarYAxis />
            <ChartTooltip />
          </BarChart>
        </section>
      ) : null}

      <section className="overflow-hidden rounded-xl border border-app-border bg-app-panel">
        <table className="w-full text-sm">
          <thead className="bg-app-surface text-left text-xs font-medium text-app-muted">
            <tr>
              <th className="border-b border-app-border px-4 py-2.5 font-medium">
                Dish
              </th>
              <th className="border-b border-app-border px-4 py-2.5 text-right font-medium">
                Price
              </th>
              <th className="border-b border-app-border px-4 py-2.5 text-right font-medium">
                Cost
              </th>
              <th className="border-b border-app-border px-4 py-2.5 text-right font-medium">
                Food cost
              </th>
              <th className="border-b border-app-border px-4 py-2.5 text-right font-medium">
                Margin
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-app-border">
            {costs.map((cost) => {
              const margin = marginPercent(cost);
              return (
                <tr key={cost.id}>
                  <td className="px-4 py-2.5 text-app-fg">{cost.name}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums text-app-fg">
                    {currency.format(cost.price)}
                  </td>
                  <td className="px-4 py-2.5 text-right tabular-nums text-app-fg">
                    {currency.format(cost.cost_per_portion)}
                  </td>
                  <td className="px-4 py-2.5 text-right tabular-nums text-app-muted">
                    {cost.food_cost_percent === null
                      ? "—"
                      : `${cost.food_cost_percent.toFixed(1)}%`}
                  </td>
                  <td className="px-4 py-2.5 text-right tabular-nums text-app-muted">
                    {margin === null ? "—" : `${margin.toFixed(1)}%`}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>
    </div>
  );
}
