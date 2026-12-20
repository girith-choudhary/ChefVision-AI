import { ArrowLeft, Sparkles } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { Area, AreaChart } from "@/components/charts/area-chart";
import { ChartTooltip } from "@/components/charts/tooltip/chart-tooltip";
import { Grid } from "@/components/charts/grid";
import { Line, LineChart } from "@/components/charts/line-chart";
import Ring from "@/components/charts/ring";
import RingChart from "@/components/charts/ring-chart";
import { RingCenter } from "@/components/charts/ring-center";
import { TabSwitch } from "@/components/kokonutui/tab-switch";

type MenuItem = {
  name: string;
  price: string;
  description: string;
  ingredients: string[];
  recipe: string[];
  prepTime: string;
  servingTime: string;
  cost: string;
  sales: string;
  dailySold: number;
  rating: number;
  costBreakdown: IngredientCost[];
};

type IngredientCost = {
  name: string;
  amount: string;
  cost: string;
};

type MenuCategory = {
  name: string;
  items: MenuItem[];
};

const menuCategories: MenuCategory[] = [
  {
    name: "Mains",
    items: [
      {
        name: "Grilled Salmon",
        price: "$24.00",
        description: "Asparagus, lemon butter, dill",
        ingredients: ["Salmon fillet", "Asparagus", "Lemon butter", "Dill"],
        recipe: ["Season the salmon.", "Grill for 8 minutes.", "Sear the asparagus.", "Finish with lemon butter and dill."],
        prepTime: "12 min",
        servingTime: "8 min",
        cost: "$8.40",
        sales: "$680",
        dailySold: 18,
        rating: 4.8,
        costBreakdown: [
          { name: "Salmon fillet", amount: "6 oz", cost: "$5.80" },
          { name: "Asparagus", amount: "4 oz", cost: "$1.25" },
          { name: "Lemon butter", amount: "1 tbsp", cost: "$0.90" },
          { name: "Dill", amount: "0.25 oz", cost: "$0.45" },
        ],
      },
      {
        name: "Mushroom Risotto",
        price: "$19.00",
        description: "Carnaroli rice, thyme, pecorino",
        ingredients: ["Carnaroli rice", "Mushrooms", "Thyme", "Pecorino", "Vegetable stock"],
        recipe: ["Toast the rice.", "Add stock in stages.", "Fold in mushrooms.", "Finish with thyme and pecorino."],
        prepTime: "10 min",
        servingTime: "22 min",
        cost: "$4.75",
        sales: "$520",
        dailySold: 14,
        rating: 4.7,
        costBreakdown: [
          { name: "Carnaroli rice", amount: "4 oz", cost: "$1.35" },
          { name: "Mushrooms", amount: "3 oz", cost: "$1.65" },
          { name: "Thyme", amount: "0.2 oz", cost: "$0.40" },
          { name: "Pecorino", amount: "1 oz", cost: "$0.85" },
          { name: "Vegetable stock", amount: "12 oz", cost: "$0.50" },
        ],
      },
      {
        name: "Short Rib Tacos",
        price: "$18.00",
        description: "Pickled onion, salsa verde, lime crema",
        ingredients: ["Braised short rib", "Tortillas", "Pickled onion", "Salsa verde", "Lime crema"],
        recipe: ["Warm the short rib.", "Char the tortillas.", "Assemble the tacos.", "Top with salsa and crema."],
        prepTime: "8 min",
        servingTime: "6 min",
        cost: "$6.20",
        sales: "$610",
        dailySold: 16,
        rating: 4.6,
        costBreakdown: [
          { name: "Braised short rib", amount: "5 oz", cost: "$4.25" },
          { name: "Tortillas", amount: "3 each", cost: "$0.75" },
          { name: "Pickled onion", amount: "1 oz", cost: "$0.35" },
          { name: "Salsa verde", amount: "1.5 oz", cost: "$0.50" },
          { name: "Lime crema", amount: "1 oz", cost: "$0.35" },
        ],
      },
    ],
  },
  {
    name: "Entree",
    items: [
      {
        name: "Caesar Salad",
        price: "$11.00",
        description: "Baby gem, parmesan, focaccia crumb",
        ingredients: ["Baby gem lettuce", "Caesar dressing", "Parmesan", "Focaccia crumb"],
        recipe: ["Toss the lettuce.", "Add the dressing.", "Top with parmesan.", "Finish with focaccia crumb."],
        prepTime: "7 min",
        servingTime: "2 min",
        cost: "$2.90",
        sales: "$440",
        dailySold: 12,
        rating: 4.5,
        costBreakdown: [
          { name: "Baby gem lettuce", amount: "3 oz", cost: "$0.85" },
          { name: "Caesar dressing", amount: "1.5 oz", cost: "$0.80" },
          { name: "Parmesan", amount: "0.8 oz", cost: "$0.85" },
          { name: "Focaccia crumb", amount: "0.5 oz", cost: "$0.40" },
        ],
      },
      {
        name: "Burrata",
        price: "$13.00",
        description: "Heirloom tomato, basil oil, grilled sourdough",
        ingredients: ["Burrata", "Heirloom tomato", "Basil oil", "Sourdough"],
        recipe: ["Grill the sourdough.", "Season the tomatoes.", "Tear the burrata.", "Plate with basil oil."],
        prepTime: "6 min",
        servingTime: "3 min",
        cost: "$4.10",
        sales: "$390",
        dailySold: 10,
        rating: 4.6,
        costBreakdown: [
          { name: "Burrata", amount: "4 oz", cost: "$2.25" },
          { name: "Heirloom tomato", amount: "3 oz", cost: "$0.75" },
          { name: "Basil oil", amount: "0.5 oz", cost: "$0.45" },
          { name: "Sourdough", amount: "1.5 oz", cost: "$0.65" },
        ],
      },
    ],
  },
  {
    name: "Desserts",
    items: [
      {
        name: "Tiramisu",
        price: "$9.00",
        description: "Espresso, mascarpone, cocoa",
        ingredients: ["Espresso", "Mascarpone", "Ladyfingers", "Cocoa"],
        recipe: ["Layer soaked ladyfingers.", "Spread mascarpone cream.", "Chill before serving.", "Dust with cocoa."],
        prepTime: "15 min",
        servingTime: "2 min",
        cost: "$2.35",
        sales: "$470",
        dailySold: 13,
        rating: 4.9,
        costBreakdown: [
          { name: "Espresso", amount: "1 oz", cost: "$0.30" },
          { name: "Mascarpone", amount: "2.5 oz", cost: "$1.20" },
          { name: "Ladyfingers", amount: "2 each", cost: "$0.60" },
          { name: "Cocoa", amount: "0.1 oz", cost: "$0.25" },
        ],
      },
      {
        name: "Affogato",
        price: "$8.00",
        description: "Vanilla gelato, espresso, amaretti",
        ingredients: ["Vanilla gelato", "Espresso", "Amaretti"],
        recipe: ["Scoop the gelato.", "Crush the amaretti.", "Pour espresso at the table."],
        prepTime: "2 min",
        servingTime: "1 min",
        cost: "$1.45",
        sales: "$360",
        dailySold: 9,
        rating: 4.4,
        costBreakdown: [
          { name: "Vanilla gelato", amount: "3 oz", cost: "$0.80" },
          { name: "Espresso", amount: "1 oz", cost: "$0.40" },
          { name: "Amaretti", amount: "1 each", cost: "$0.25" },
        ],
      },
    ],
  },
  {
    name: "Sides",
    items: [
      {
        name: "Truffle Fries",
        price: "$8.00",
        description: "Parmesan, truffle oil, parsley",
        ingredients: ["Potatoes", "Truffle oil", "Parmesan", "Parsley"],
        recipe: ["Cut and blanch the potatoes.", "Fry until golden.", "Toss with truffle oil and parmesan.", "Finish with parsley."],
        prepTime: "5 min",
        servingTime: "4 min",
        cost: "$1.80",
        sales: "$320",
        dailySold: 21,
        rating: 4.7,
        costBreakdown: [
          { name: "Potatoes", amount: "8 oz", cost: "$0.70" },
          { name: "Truffle oil", amount: "0.5 tbsp", cost: "$0.60" },
          { name: "Parmesan", amount: "0.5 oz", cost: "$0.35" },
          { name: "Parsley", amount: "0.1 oz", cost: "$0.15" },
        ],
      },
      {
        name: "Charred Broccolini",
        price: "$9.00",
        description: "Garlic, chili flake, lemon",
        ingredients: ["Broccolini", "Garlic", "Chili flake", "Lemon"],
        recipe: ["Blanch the broccolini.", "Char on the grill.", "Toss with garlic and chili.", "Finish with lemon."],
        prepTime: "4 min",
        servingTime: "5 min",
        cost: "$2.20",
        sales: "$280",
        dailySold: 12,
        rating: 4.5,
        costBreakdown: [
          { name: "Broccolini", amount: "6 oz", cost: "$1.30" },
          { name: "Garlic", amount: "0.2 oz", cost: "$0.20" },
          { name: "Chili flake", amount: "0.05 oz", cost: "$0.10" },
          { name: "Lemon", amount: "0.5 each", cost: "$0.60" },
        ],
      },
    ],
  },
];

const sectionOrder = ["Entree", "Mains", "Sides", "Desserts"];
const menuSections = sectionOrder
  .map((name) => menuCategories.find((category) => category.name === name))
  .filter((category): category is MenuCategory => category !== undefined);

const PUSH = { type: "spring", duration: 0.42, bounce: 0 } as const;

const detailTabs = [
  { id: "recipe", label: "Recipe" },
  { id: "sales", label: "Sales" },
  { id: "costs", label: "Costs" },
  { id: "insights", label: "Insights" },
] as const;
type DetailTab = (typeof detailTabs)[number]["id"];

const parseMoney = (value: string) => Number(value.replace(/[$,]/g, ""));

function getSalesTrend(item: MenuItem) {
  const price = parseMoney(item.price);
  const base = item.dailySold;

  return [0.88, 1.08, 1.16, 0.92, 1.03, 1.24, 1.1].map((multiplier, index) => {
    const covers = Math.max(3, Math.round(base * multiplier));
    const revenue = covers * price;
    const marginPercent = ((price - parseMoney(item.cost)) / price) * 100;

    return {
      date: new Date(2026, 11, index + 1),
      day: ["Thu", "Fri", "Sat", "Sun", "Mon", "Tue", "Wed"][index],
      revenue,
      covers,
      margin: Number((marginPercent + ((index % 3) - 1) * 0.8).toFixed(1)),
    };
  });
}

function getIngredientCosts(item: MenuItem) {
  return item.costBreakdown.map((ingredient) => ({
    name: ingredient.name,
    cost: parseMoney(ingredient.cost),
  }));
}

function getInsights(item: MenuItem, margin: number) {
  return [
    margin >= 70
      ? { label: "Premium margin", detail: `At ${margin.toFixed(1)}%, this dish can absorb a small ingredient swing.`, tone: "positive" }
      : margin >= 60
        ? { label: "Healthy margin", detail: `At ${margin.toFixed(1)}%, pricing is aligned with menu targets.`, tone: "neutral" }
        : { label: "Cost pressure", detail: `At ${margin.toFixed(1)}%, review portion size or supplier pricing.`, tone: "warning" },
    item.dailySold >= 15
      ? { label: "High velocity", detail: `${item.dailySold} sold per day. Protect prep supply and station readiness.`, tone: "positive" }
      : { label: "Steady demand", detail: `${item.dailySold} sold per day. Watch whether rating drives menu placement.`, tone: "neutral" },
    item.rating >= 4.7
      ? { label: "Guest favorite", detail: `The ${item.rating.toFixed(1)} rating supports featuring it on the menu.`, tone: "positive" }
      : { label: "Improve consistency", detail: `The ${item.rating.toFixed(1)} rating suggests tightening execution standards.`, tone: "warning" },
  ];
}

function DetailCard({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <section className="min-w-0">
      <div className="min-w-0">
        <h3 className="font-display text-base font-semibold tracking-tight text-slate-900">{title}</h3>
        <p className="mt-1 text-xs text-slate-500">{description}</p>
      </div>
      {children}
    </section>
  );
}

export default function ItemsPage() {
  const [selectedItemName, setSelectedItemName] = useState<string | null>(null);
  const [detailTab, setDetailTab] = useState<DetailTab>("recipe");
  const selectedItem = menuCategories
    .flatMap((category) => category.items.map((item) => ({ item, category })))
    .find((entry) => entry.item.name === selectedItemName) ?? null;

  const selectedMargin = selectedItem
    ? ((parseMoney(selectedItem.item.price) - parseMoney(selectedItem.item.cost)) / parseMoney(selectedItem.item.price)) * 100
    : 0;
  const ingredientCosts = selectedItem ? getIngredientCosts(selectedItem.item) : [];
  const totalIngredientCost = ingredientCosts.reduce((sum, ingredient) => sum + ingredient.cost, 0);

  return (
    <div className="flex flex-col gap-4">
      <div className="relative overflow-hidden rounded-lg">
        <AnimatePresence initial={false} mode="popLayout">
          {selectedItem ? (
            <motion.div
              key={selectedItem.item.name}
              animate={{ x: 0, opacity: 1 }}
              className="z-10 w-full bg-app-panel p-4 sm:p-6"
              exit={{ x: "100%", opacity: 0 }}
              initial={{ x: "100%", opacity: 0.6 }}
              transition={PUSH}
            >
              <div className="relative flex items-center">
                <button
                  type="button"
                  onClick={() => setSelectedItemName(null)}
                  className="inline-flex cursor-pointer items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50"
                >
                  <ArrowLeft className="size-3.5" />
                  Items
                </button>
                <span className="pointer-events-none absolute inset-x-0 text-center text-app font-semibold uppercase tracking-wide text-slate-500">
                  {selectedItem.item.name}
                </span>
              </div>

              <div className="mt-5">
                <TabSwitch
                  id="menu-detail"
                  onChange={setDetailTab}
                  options={detailTabs.map((tab) => ({ label: tab.label, value: tab.id }))}
                  value={detailTab}
                />
              </div>

              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                {detailTab === "sales" ? (
                  <>
                <DetailCard title="Sales trend" description="Seven-day revenue and covers from point-of-sale demand.">
                  <AreaChart
                    aspectRatio="16 / 8"
                    className="mt-4"
                    data={getSalesTrend(selectedItem.item)}
                    xDataKey="date"
                    margin={{ top: 24, right: 24, bottom: 24, left: 24 }}
                  >
                    <Grid horizontal vertical={false} />
                    <Area dataKey="revenue" fill="var(--chart-1)" fillOpacity={0.6} gradientToOpacity={0.2} strokeWidth={3} />
                    <ChartTooltip />
                  </AreaChart>
                </DetailCard>

                <DetailCard title="Margin trajectory" description="Margin percentage as ingredient and demand inputs shift.">
                  <LineChart
                    aspectRatio="16 / 8"
                    className="mt-4"
                    data={getSalesTrend(selectedItem.item)}
                    xDataKey="date"
                    margin={{ top: 24, right: 24, bottom: 24, left: 24 }}
                  >
                    <Grid horizontal vertical={false} />
                    <Line dataKey="margin" showMarkers stroke="var(--chart-2)" strokeWidth={3} />
                    <ChartTooltip />
                  </LineChart>
                </DetailCard>
                  </>
                ) : null}

                {detailTab === "costs" ? (
                <DetailCard title="Ingredient cost breakdown" description="Share of recipe cost by ingredient.">
                  <div className="mt-4 h-64">
                    <RingChart
                      data={ingredientCosts.map((ingredient) => ({
                        label: ingredient.name,
                        value: ingredient.cost,
                        maxValue: totalIngredientCost,
                      }))}
                    >
                      {ingredientCosts.map((ingredient, index) => (
                        <Ring key={ingredient.name} index={index} />
                      ))}
                      <RingCenter
                        defaultLabel="Total cost"
                        formatOptions={{ maximumFractionDigits: 2 }}
                        prefix="$"
                      />
                    </RingChart>
                  </div>
                </DetailCard>
                ) : null}

                {detailTab === "recipe" ? (
                  <div className="overflow-hidden">
                    <table className="w-full text-sm">
                      <thead className="bg-slate-50 text-left text-xs font-medium text-slate-500">
                        <tr>
                          <th className="border-b border-slate-100 py-2.5 pl-4 pr-4 font-medium">Ingredient</th>
                          <th className="border-b border-slate-100 py-2.5 pr-4 text-right font-medium">Amount</th>
                          <th className="border-b border-slate-100 py-2.5 pr-4 text-right font-medium">Cost</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {selectedItem.item.costBreakdown.map((ingredient) => (
                          <tr key={ingredient.name}>
                            <td className="py-2.5 pl-4 pr-4 text-slate-700">{ingredient.name}</td>
                            <td className="py-2.5 pr-4 text-right text-slate-500">{ingredient.amount}</td>
                            <td className="py-2.5 pr-4 text-right text-slate-900">{ingredient.cost}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : null}

                {detailTab === "insights" ? (
                <DetailCard title="Insights" description="Margin, demand, and guest-response recommendations.">
                  <div className="mt-4 space-y-2">
                    {getInsights(selectedItem.item, selectedMargin).map((insight) => (
                      <article key={insight.label} className="rounded-lg bg-slate-50 p-3">
                        <div className="flex items-center gap-2">
                          <span className={`size-1.5 rounded-full ${insight.tone === "positive" ? "bg-emerald-500" : insight.tone === "warning" ? "bg-amber-500" : "bg-slate-400"}`} />
                          <h4 className="text-sm font-semibold text-slate-900">{insight.label}</h4>
                        </div>
                        <p className="mt-1 text-xs leading-5 text-slate-600">{insight.detail}</p>
                      </article>
                    ))}
                  </div>
                </DetailCard>
                ) : null}
              </div>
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
                {menuSections.map((category) => (
                  <section
                    className="py-5"
                    key={category.name}
                  >
                    <h2 className="font-display text-xs font-semibold uppercase tracking-[0.18em] text-app-subtle">
                      {category.name}
                    </h2>
                    <ul className="mt-3 space-y-1">
                      {category.items.map((item) => (
                        <li key={item.name}>
                          <button
                            className="w-full py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-app-ring"
                            onClick={() => setSelectedItemName(item.name)}
                            type="button"
                          >
                            <span className="flex items-baseline gap-2">
                              <span className="font-display text-sm font-medium text-app-fg">
                                {item.name}
                              </span>
                              <span className="h-px flex-1 border-b border-dotted border-app-border" />
                              <span className="shrink-0 text-sm font-semibold tabular-nums text-app-fg">
                                {item.price}
                              </span>
                            </span>
                            <span className="mt-0.5 block text-xs text-app-muted">
                              {item.description}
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
