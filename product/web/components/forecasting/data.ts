export type ForecastView = "floor" | "office";
export type ReportTone = "emerald" | "indigo" | "sky" | "amber" | "rose" | "slate";

export const views: ForecastView[] = ["floor", "office"];
export const scopes = ["Company", "Downtown", "Northgate", "Riverside"] as const;
export const dishFilters = ["All", "Best seller", "Low seller", "Price review", "Margin risk"] as const;
export const aiQuickAnswers = [
  "Riverside protein variance added 1.8 points to food cost.",
  "Close the Downtown leakage corrective action before Friday prep.",
  "Street tacos can take $0.75 with under 1% volume risk.",
];

export interface ForecastFigure {
  id: string;
  label: string;
  value: number;
  prefix?: string;
  suffix?: string;
  change: number;
  detail: string;
  goodWhenDown?: boolean;
}

export interface DemandPoint {
  [key: string]: unknown;
  date: Date;
  revenue: number;
  covers: number;
  laborPercent: number;
  day: string;
  service: string;
  events: number;
}

export interface StockVariance {
  id: string;
  item: string;
  location: string;
  category: string;
  openingValue: number;
  purchased: number;
  usedTheoretical: number;
  usedActual: number;
  variancePercent: number;
  remaining: number;
  closingValue: number;
  issue: "Leakage" | "Waste" | "Count" | "Price";
  correctiveClosed: boolean;
}

export interface CostException {
  id: string;
  item: string;
  supplier: string;
  priceChange: number;
  category: string;
  menuMarginImpact: number;
  action: string;
}

export interface CategoryBudget {
  id: string;
  category: string;
  budget: number;
  actual: number;
  coverage: number;
}

export interface DishPerformance {
  [key: string]: unknown;
  id: string;
  dish: string;
  mix: number;
  contribution: number;
  margin: number;
  classification: "Best seller" | "Low seller" | "Price review" | "Margin risk";
  recommendation: string;
}

export interface OperationalIssue {
  id: string;
  issue: string;
  locations: string;
  occurrences: number;
  score: number;
  closed: number;
  owner: string;
}

export interface OutletPerformance {
  outlet: string;
  region: string;
  health: number;
  variance: number;
  foodCost: number;
  laborCost: number;
}

export interface DailyPnl {
  date: string;
  sales: number;
  controllablePnl: number;
  foodCost: number;
  laborCost: number;
  primeCost: number;
}

export interface DataFeed {
  id: string;
  source: string;
  status: "Connected" | "Imported" | "Action" | "Manual";
  cadence: string;
  coverage: number;
}

export const forecastFigures: ForecastFigure[] = [
  { id: "health", label: "Health", value: 88, change: 2.4, detail: "All locations" },
  { id: "sales", label: "Sales", value: 48250, prefix: "$", change: 8.4, detail: "Next 7 days" },
  { id: "covers", label: "Covers", value: 2418, change: 3.9, detail: "Peak 420 on Sat" },
  { id: "pnl", label: "Controllable P&L", value: 7420, prefix: "$", change: 5.1, detail: "Today" },
  { id: "food", label: "Food cost", value: 31.2, suffix: "%", change: 0.7, detail: "Theory 30%", goodWhenDown: true },
  { id: "labor", label: "Labor", value: 28.6, suffix: "%", change: -1.2, detail: "Of sales", goodWhenDown: true },
  { id: "prime", label: "Prime cost", value: 59.8, suffix: "%", change: -0.5, detail: "Food + labor", goodWhenDown: true },
];

export const demandForecast: DemandPoint[] = [
  { date: new Date("2026-12-04"), day: "Fri", service: "All day", revenue: 5420, covers: 296, laborPercent: 27.4, events: 18 },
  { date: new Date("2026-12-05"), day: "Sat", service: "Peak", revenue: 7180, covers: 420, laborPercent: 24.8, events: 26 },
  { date: new Date("2026-12-06"), day: "Sun", service: "All day", revenue: 6890, covers: 312, laborPercent: 25.2, events: 8 },
  { date: new Date("2026-12-07"), day: "Mon", service: "All day", revenue: 5240, covers: 186, laborPercent: 29.6, events: 4 },
  { date: new Date("2026-12-08"), day: "Tue", service: "All day", revenue: 5740, covers: 204, laborPercent: 30.2, events: 6 },
  { date: new Date("2026-12-09"), day: "Wed", service: "All day", revenue: 6120, covers: 248, laborPercent: 28.4, events: 10 },
  { date: new Date("2026-12-10"), day: "Thu", service: "All day", revenue: 6850, covers: 322, laborPercent: 26.8, events: 14 },
];

export const stockVariances: StockVariance[] = [
  { id: "chicken", item: "Chicken breast", location: "Downtown", category: "Protein", openingValue: 4200, purchased: 2800, usedTheoretical: 4900, usedActual: 5580, variancePercent: 13.9, remaining: 1280, closingValue: 1420, issue: "Leakage", correctiveClosed: false },
  { id: "produce", item: "Mixed produce", location: "Riverside", category: "Produce", openingValue: 1800, purchased: 2200, usedTheoretical: 3100, usedActual: 3480, variancePercent: 12.3, remaining: 430, closingValue: 520, issue: "Waste", correctiveClosed: false },
  { id: "beef", item: "Ground beef", location: "Downtown", category: "Protein", openingValue: 2600, purchased: 1900, usedTheoretical: 3300, usedActual: 3480, variancePercent: 5.5, remaining: 860, closingValue: 1020, issue: "Count", correctiveClosed: true },
  { id: "coffee", item: "Espresso beans", location: "Northgate", category: "Dry goods", openingValue: 940, purchased: 680, usedTheoretical: 1120, usedActual: 1160, variancePercent: 3.6, remaining: 410, closingValue: 460, issue: "Price", correctiveClosed: true },
];

export const inventoryValue = [
  { date: new Date("2026-12-01"), opening: 48200, closing: 49400, purchased: 16400, used: 15200 },
  { date: new Date("2026-12-02"), opening: 49400, closing: 48700, purchased: 12800, used: 13500 },
  { date: new Date("2026-12-03"), opening: 48700, closing: 50100, purchased: 15900, used: 14500 },
  { date: new Date("2026-12-04"), opening: 50100, closing: 49600, purchased: 12100, used: 12600 },
  { date: new Date("2026-12-05"), opening: 49600, closing: 51400, purchased: 17300, used: 15500 },
];

export const costExceptions: CostException[] = [
  { id: "beef", item: "Ground beef", supplier: "Metro Foods", priceChange: 14.2, category: "Protein", menuMarginImpact: 2.8, action: "Review burger price" },
  { id: "olive", item: "Olive oil", supplier: "Aster Provisions", priceChange: 9.6, category: "Dry goods", menuMarginImpact: 1.1, action: "Batch size check" },
  { id: "salmon", item: "Salmon", supplier: "Coastline", priceChange: -4.8, category: "Protein", menuMarginImpact: 1.9, action: "Feature salmon" },
];

export const categoryBudgets: CategoryBudget[] = [
  { id: "protein", category: "Protein", budget: 12400, actual: 13180, coverage: 106 },
  { id: "produce", category: "Produce", budget: 6800, actual: 6450, coverage: 95 },
  { id: "dry", category: "Dry goods", budget: 5400, actual: 5180, coverage: 96 },
  { id: "beverage", category: "Beverage", budget: 4200, actual: 3990, coverage: 95 },
];

export const dishPerformance: DishPerformance[] = [
  { id: "burger", dish: "Smash burger", mix: 18.4, contribution: 9.4, margin: 63, classification: "Best seller", recommendation: "Hold price" },
  { id: "bowl", dish: "Harvest bowl", mix: 12.1, contribution: 8.8, margin: 66, classification: "Best seller", recommendation: "Feature at peak" },
  { id: "tacos", dish: "Street tacos", mix: 14.8, contribution: 5.2, margin: 48, classification: "Price review", recommendation: "Raise $0.75" },
  { id: "pasta", dish: "Truffle pasta", mix: 6.2, contribution: 4.1, margin: 44, classification: "Margin risk", recommendation: "Reduce waste" },
  { id: "salad", dish: "Beet salad", mix: 3.4, contribution: 6.2, margin: 59, classification: "Low seller", recommendation: "Bundle special" },
];

export const operationalIssues: OperationalIssue[] = [
  { id: "closing", issue: "Closing checklist missed", locations: "4 locations", occurrences: 18, score: 82, closed: 5, owner: "GM" },
  { id: "temp", issue: "Walk-in temperature log gap", locations: "3 locations", occurrences: 11, score: 74, closed: 7, owner: "Sous chef" },
  { id: "portion", issue: "Protein portion variance", locations: "Downtown, Riverside", occurrences: 9, score: 68, closed: 3, owner: "Kitchen lead" },
];

export const outletPerformance: OutletPerformance[] = [
  { outlet: "Downtown", region: "West", health: 91, variance: 4.8, foodCost: 29.6, laborCost: 27.2 },
  { outlet: "Northgate", region: "North", health: 88, variance: 6.2, foodCost: 31.2, laborCost: 28.6 },
  { outlet: "Riverside", region: "West", health: 79, variance: 12.1, foodCost: 33.8, laborCost: 31.4 },
];

export const dailyPnl: DailyPnl[] = [
  { date: "Dec 1", sales: 5240, controllablePnl: 720, foodCost: 30.4, laborCost: 27.8, primeCost: 58.2 },
  { date: "Dec 2", sales: 4820, controllablePnl: 560, foodCost: 31.8, laborCost: 29.1, primeCost: 60.9 },
  { date: "Dec 3", sales: 6180, controllablePnl: 980, foodCost: 29.7, laborCost: 27.2, primeCost: 56.9 },
  { date: "Dec 4", sales: 5420, controllablePnl: 740, foodCost: 31.2, laborCost: 28.6, primeCost: 59.8 },
];

export const dataFeeds: DataFeed[] = [
  { id: "pos", source: "POS sales (read-only)", status: "Connected", cadence: "Hourly", coverage: 100 },
  { id: "pmix", source: "PMIX", status: "Imported", cadence: "Daily", coverage: 100 },
  { id: "labor", source: "Labor system", status: "Connected", cadence: "Hourly", coverage: 98 },
  { id: "invoice", source: "Invoices", status: "Imported", cadence: "Daily", coverage: 96 },
  { id: "accounting", source: "Accounting", status: "Connected", cadence: "Daily", coverage: 94 },
  { id: "daily", source: "Daily sales entry", status: "Manual", cadence: "Daily", coverage: 100 },
];

export const reportActions = [
  { id: "daily", label: "Daily P&L", tone: "sky" as ReportTone },
  { id: "usage", label: "Food usage", tone: "indigo" as ReportTone },
  { id: "price", label: "Price movement", tone: "amber" as ReportTone },
  { id: "weekly", label: "Leadership", tone: "emerald" as ReportTone },
];

export const functionCoverage = [
  "Identification of recurring non-compliance",
  "Stock variance identification",
  "Theoretical usage compared with actual usage",
  "Waste and stock leakage detection",
  "One operational health score per location",
  "Outlet rankings and performance comparisons",
  "Regional and company-wide reporting",
  "Recurring problems identified across locations",
  "Confirmation that corrective actions are closed",
  "Weekly management and leadership reports",
  "AI questions about operational performance",
  "Read-only POS data connections",
  "Identify unexpected price increases",
  "Opening and closing inventory values",
  "Inventory value changes over a selected period",
  "Track stock purchased, used and remaining",
  "Identify discrepancies and potential waste",
  "Daily controllable profit-and-loss reporting",
  "Daily sales reporting",
  "Actual food cost",
  "Theoretical food cost",
  "Actual versus theoretical ingredient usage",
  "Food usage reports",
  "Inventory and purchasing analysis",
  "Price movement reports",
  "Ingredient price alerts",
  "Category budgets",
  "Budget versus actual spending",
  "Food cost as a percentage of sales",
  "Labor cost summaries",
  "Prime cost tracking (food plus labor)",
  "Week-over-week and year-over-year sales comparisons",
  "Sales mix analysis",
  "Dish-level contribution and profitability analysis",
  "Identify best-selling and high-margin dishes",
  "Identify popular dishes with low margins",
  "Identify low-selling dishes",
  "Assess the impact of ingredient price changes on menu margins",
  "Support menu pricing decisions",
  "POS sales data import",
  "Product mix (PMIX) data import",
  "Daily sales entries and reporting",
  "Consolidated reporting across multiple restaurants",
  "AI assistant for questions about costs and financial performance",
] as const;

export const aiPrompts = [
  "Why did food cost rise?",
  "Which locations need action today?",
  "Which dishes should we reprice?",
  "How did sales compare YoY?",
];
