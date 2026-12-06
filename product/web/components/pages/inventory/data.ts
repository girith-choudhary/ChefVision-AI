export type StockItem = {
  id: string;
  name: string;
  category: string;
  outlet: string;
  location: string;
  quantity: number;
  unit: string;
  par: number;
  target: number;
  unitCost: number;
  costSource: string;
  costUpdated: string;
  conversion: string;
  actualUsage: number;
  theoreticalUsage: number;
  purchased30d: number;
  used30d: number;
  lastCount: string;
  supplier: string;
  priceChange: number;
  posConnected: boolean;
};

export type CountSheet = {
  id: string;
  location: string;
  date: string;
  status: "Open" | "Complete";
  varianceCost: number | null;
  items: Array<{
    id: string;
    name: string;
    expected: number;
    counted: number | null;
    unit: string;
    conversion: string;
    wasteReason?: string;
  }>;
};

export type ValuePeriod = {
  label: string;
  opening: number;
  purchased: number;
  used: number;
  closing: number;
  variance: number;
};

export type ChecklistTask = {
  id: string;
  title: string;
  list: string;
  frequency: "Daily" | "Weekly" | "Monthly";
  outlet: string;
  department: string;
  shift: string;
  owner: string;
  due: string;
  status: "Complete" | "Due" | "Overdue" | "Blocked" | "Scheduled";
  pass: boolean | null;
  temperature: { reading: number; min: number; max: number; unit: string } | null;
  photo: "Submitted" | "Required" | "Verified" | "Rejected" | null;
  aiCheck: string | null;
  sop: string;
  escalated: boolean;
};

export type ChecklistAudit = {
  id: string;
  type: string;
  outlet: string;
  date: string;
  score: number;
  failures: number;
  openActions: number;
  repeatPattern: string;
};

export type CorrectiveAction = {
  id: string;
  issue: string;
  owner: string;
  due: string;
  status: "Open" | "Escalated" | "Closed";
  evidence: string;
};

export type EquipmentAsset = {
  id: string;
  name: string;
  category: string;
  outlet: string;
  location: string;
  status: "Running" | "Attention" | "Down" | "Service due";
  warranty: string;
  contract: string;
  installed: string;
  repeatFaults: number;
  lastService: string;
  decision: string;
};

export type TemperatureSensor = {
  id: string;
  asset: string;
  location: string;
  reading: number;
  min: number;
  max: number;
  unit: string;
  status: "Stable" | "Alert" | "Offline";
  trend: number;
};

export type WorkOrder = {
  id: string;
  asset: string;
  issue: string;
  owner: string;
  due: string;
  priority: "Emergency" | "High" | "Normal";
  status: "Open" | "In repair" | "Escalated" | "Closed";
};

export type MaintenanceTask = {
  id: string;
  asset: string;
  task: string;
  frequency: string;
  due: string;
  status: "Overdue" | "Today" | "Scheduled";
};

export type ServiceRecord = {
  id: string;
  asset: string;
  date: string;
  fault: string;
  cost: number;
  downtime: string;
  result: string;
};

export const inventoryOutlets = ["Downtown", "Harbor", "Airport"];

export const stockCategories = [
  "Protein",
  "Seafood",
  "Produce",
  "Dairy",
  "Dry goods",
  "Beverage",
];

export const stockLocations = [
  "Walk-in cooler",
  "Freezer",
  "Dry storage",
  "Bar",
  "Main kitchen",
];

export const stockItems: StockItem[] = [
  { id: "chicken-thighs", name: "Chicken thighs", category: "Protein", outlet: "Downtown", location: "Walk-in cooler", quantity: 64, unit: "lb", par: 80, target: 100, unitCost: 6.2, costSource: "INV-8841", costUpdated: "Oct 10", conversion: "1 case = 40 lb", actualUsage: 118, theoreticalUsage: 104, purchased30d: 240, used30d: 228, lastCount: "Oct 12", supplier: "Premium Meats", priceChange: 6.5, posConnected: true },
  { id: "salmon", name: "Salmon fillet", category: "Seafood", outlet: "Downtown", location: "Walk-in cooler", quantity: 22, unit: "lb", par: 40, target: 55, unitCost: 13, costSource: "INV-8841", costUpdated: "Oct 10", conversion: "1 case = 20 lb", actualUsage: 68, theoreticalUsage: 57, purchased30d: 130, used30d: 121, lastCount: "Oct 12", supplier: "Coastal Fish", priceChange: 2.4, posConnected: true },
  { id: "beef-brisket", name: "Beef brisket", category: "Protein", outlet: "Downtown", location: "Freezer", quantity: 38, unit: "lb", par: 35, target: 50, unitCost: 8.4, costSource: "INV-8839", costUpdated: "Oct 9", conversion: "1 pack = 15 lb", actualUsage: 74, theoreticalUsage: 72, purchased30d: 150, used30d: 138, lastCount: "Oct 11", supplier: "Premium Meats", priceChange: -1.2, posConnected: true },
  { id: "pork-shoulder", name: "Pork shoulder", category: "Protein", outlet: "Harbor", location: "Freezer", quantity: 45, unit: "lb", par: 45, target: 60, unitCost: 5.15, costSource: "INV-8838", costUpdated: "Oct 9", conversion: "1 case = 45 lb", actualUsage: 59, theoreticalUsage: 61, purchased30d: 120, used30d: 112, lastCount: "Oct 11", supplier: "Premium Meats", priceChange: 0, posConnected: true },
  { id: "baby-gem", name: "Baby gem lettuce", category: "Produce", outlet: "Harbor", location: "Walk-in cooler", quantity: 11, unit: "case", par: 18, target: 24, unitCost: 21.5, costSource: "INV-8838", costUpdated: "Oct 9", conversion: "1 case = 12 ct", actualUsage: 26, theoreticalUsage: 21, purchased30d: 55, used30d: 50, lastCount: "Oct 12", supplier: "Green Line", priceChange: 11.2, posConnected: true },
  { id: "heirloom-tomato", name: "Heirloom tomatoes", category: "Produce", outlet: "Harbor", location: "Walk-in cooler", quantity: 29, unit: "lb", par: 25, target: 35, unitCost: 4.3, costSource: "INV-8835", costUpdated: "Oct 7", conversion: "1 case = 25 lb", actualUsage: 38, theoreticalUsage: 39, purchased30d: 90, used30d: 85, lastCount: "Oct 10", supplier: "Green Line", priceChange: 4.1, posConnected: true },
  { id: "delicata-squash", name: "Delicata squash", category: "Produce", outlet: "Airport", location: "Dry storage", quantity: 92, unit: "lb", par: 70, target: 80, unitCost: 2.1, costSource: "INV-8835", costUpdated: "Oct 7", conversion: "1 case = 35 lb", actualUsage: 47, theoreticalUsage: 48, purchased30d: 100, used30d: 88, lastCount: "Oct 9", supplier: "Valley Produce", priceChange: -3, posConnected: false },
  { id: "cultured-butter", name: "Cultured butter", category: "Dairy", outlet: "Airport", location: "Walk-in cooler", quantity: 26, unit: "lb", par: 30, target: 40, unitCost: 5.8, costSource: "INV-8835", costUpdated: "Oct 7", conversion: "1 case = 36 lb", actualUsage: 42, theoreticalUsage: 39, purchased30d: 85, used30d: 81, lastCount: "Oct 10", supplier: "Dairy Direct", priceChange: 7.8, posConnected: false },
  { id: "burrata", name: "Burrata", category: "Dairy", outlet: "Downtown", location: "Walk-in cooler", quantity: 9, unit: "each", par: 18, target: 24, unitCost: 7.4, costSource: "INV-8835", costUpdated: "Oct 7", conversion: "1 case = 12 each", actualUsage: 24, theoreticalUsage: 17, purchased30d: 60, used30d: 55, lastCount: "Oct 12", supplier: "Dairy Direct", priceChange: 5.5, posConnected: true },
  { id: "bread-flour", name: "Bread flour", category: "Dry goods", outlet: "Downtown", location: "Dry storage", quantity: 104, unit: "lb", par: 120, target: 150, unitCost: 0.72, costSource: "INV-8829", costUpdated: "Oct 3", conversion: "1 sack = 50 lb", actualUsage: 135, theoreticalUsage: 137, purchased30d: 300, used30d: 288, lastCount: "Oct 8", supplier: "Mill Supply", priceChange: 1.4, posConnected: true },
  { id: "olive-oil", name: "Extra-virgin olive oil", category: "Dry goods", outlet: "Harbor", location: "Dry storage", quantity: 16, unit: "3L tin", par: 12, target: 18, unitCost: 48, costSource: "INV-8829", costUpdated: "Oct 3", conversion: "1 case = 6 tin", actualUsage: 14, theoreticalUsage: 12, purchased30d: 30, used30d: 26, lastCount: "Oct 7", supplier: "Olive Import", priceChange: 18.5, posConnected: true },
  { id: "kosher-salt", name: "Kosher salt", category: "Dry goods", outlet: "Airport", location: "Dry storage", quantity: 48, unit: "lb", par: 30, target: 40, unitCost: 1.15, costSource: "INV-8829", costUpdated: "Oct 3", conversion: "1 bag = 25 lb", actualUsage: 19, theoreticalUsage: 19, purchased30d: 45, used30d: 38, lastCount: "Oct 6", supplier: "Mill Supply", priceChange: 0, posConnected: false },
  { id: "house-wine", name: "House red wine", category: "Beverage", outlet: "Downtown", location: "Bar", quantity: 11, unit: "btl", par: 24, target: 30, unitCost: 9.4, costSource: "INV-8841", costUpdated: "Oct 10", conversion: "1 case = 12 btl", actualUsage: 35, theoreticalUsage: 31, purchased30d: 70, used30d: 68, lastCount: "Oct 12", supplier: "Vine Select", priceChange: 2.9, posConnected: true },
  { id: "espresso", name: "Espresso beans", category: "Beverage", outlet: "Airport", location: "Bar", quantity: 6.5, unit: "kg", par: 8, target: 12, unitCost: 14.8, costSource: "INV-8829", costUpdated: "Oct 3", conversion: "1 case = 6 kg", actualUsage: 17, theoreticalUsage: 15, purchased30d: 35, used30d: 33, lastCount: "Oct 11", supplier: "Roast Lab", priceChange: 9.6, posConnected: true },
];

export const countSheets: CountSheet[] = [
  {
    id: "CS-1042",
    location: "Walk-in cooler",
    date: "Oct 12",
    status: "Open",
    varianceCost: null,
    items: [
      { id: "c1", name: "Chicken thighs", expected: 14.2, counted: null, unit: "lb", conversion: "1 case = 40 lb" },
      { id: "c2", name: "Salmon fillet", expected: 8, counted: null, unit: "lb", conversion: "1 case = 20 lb" },
      { id: "c3", name: "Burrata", expected: 12, counted: null, unit: "each", conversion: "1 case = 12 each" },
      { id: "c4", name: "Cultured butter", expected: 18, counted: null, unit: "lb", conversion: "1 case = 36 lb" },
    ],
  },
  {
    id: "CS-1041",
    location: "Dry storage",
    date: "Oct 5",
    status: "Complete",
    varianceCost: -18.4,
    items: [
      { id: "c5", name: "Bread flour", expected: 19, counted: 18, unit: "lb", conversion: "1 sack = 50 lb" },
      { id: "c6", name: "Olive oil", expected: 11.5, counted: 10.9, unit: "tin", conversion: "1 case = 6 tin", wasteReason: "Unrecorded spill" },
      { id: "c7", name: "Kosher salt", expected: 24, counted: 24, unit: "lb", conversion: "1 bag = 25 lb" },
    ],
  },
  {
    id: "CS-1040",
    location: "Walk-in cooler",
    date: "Sep 28",
    status: "Complete",
    varianceCost: -42.1,
    items: [
      { id: "c8", name: "Chicken thighs", expected: 16.5, counted: 13.9, unit: "lb", conversion: "1 case = 40 lb", wasteReason: "Spoilage" },
      { id: "c9", name: "Heirloom tomatoes", expected: 36, counted: 31.2, unit: "lb", conversion: "1 case = 25 lb", wasteReason: "Prep trim" },
      { id: "c10", name: "Baby gem lettuce", expected: 12, counted: 8.8, unit: "case", conversion: "1 case = 12 ct", wasteReason: "Under review" },
    ],
  },
];

export const valuePeriods: ValuePeriod[] = [
  { label: "Sep 15-21", opening: 28400, purchased: 6180, used: 5940, closing: 28640, variance: 180 },
  { label: "Sep 22-28", opening: 28640, purchased: 5420, used: 6110, closing: 27950, variance: -540 },
  { label: "Sep 29-Oct 5", opening: 27950, purchased: 7240, used: 6480, closing: 28710, variance: 420 },
  { label: "Oct 6-12", opening: 28710, purchased: 6890, used: 7310, closing: 28290, variance: -760 },
];

export const checklistTasks: ChecklistTask[] = [
  { id: "T-201", title: "Walk-in temperature check", list: "Opening — Kitchen", frequency: "Daily", outlet: "Downtown", department: "Kitchen", shift: "AM", owner: "Alex Rivera", due: "07:00", status: "Complete", pass: true, temperature: { reading: 2.5, min: 0, max: 4, unit: "°C" }, photo: "Verified", aiCheck: "Match", sop: "SOP-TEMP-01", escalated: false },
  { id: "T-202", title: "Freezer temperature check", list: "Opening — Kitchen", frequency: "Daily", outlet: "Downtown", department: "Kitchen", shift: "AM", owner: "Alex Rivera", due: "07:15", status: "Overdue", pass: null, temperature: { reading: -14, min: -18, max: -12, unit: "°C" }, photo: "Required", aiCheck: null, sop: "SOP-TEMP-01", escalated: true },
  { id: "T-203", title: "Sanitize prep surfaces", list: "Opening — Kitchen", frequency: "Daily", outlet: "Downtown", department: "Kitchen", shift: "AM", owner: "Priya Shah", due: "08:00", status: "Due", pass: null, temperature: null, photo: "Required", aiCheck: null, sop: "SOP-CLEAN-04", escalated: false },
  { id: "T-204", title: "Front-of-house floor check", list: "Opening — FOH", frequency: "Daily", outlet: "Harbor", department: "Front of house", shift: "AM", owner: "Dana Cole", due: "09:00", status: "Due", pass: null, temperature: null, photo: "Required", aiCheck: null, sop: "SOP-FOH-02", escalated: false },
  { id: "T-205", title: "Fryer deep clean", list: "Deep clean", frequency: "Weekly", outlet: "Airport", department: "Kitchen", shift: "PM", owner: "Marco Diaz", due: "Fri", status: "Blocked", pass: false, temperature: null, photo: "Rejected", aiCheck: "Missing guard", sop: "SOP-CLEAN-11", escalated: true },
  { id: "T-206", title: "Fire suppression inspection", list: "Safety audit", frequency: "Monthly", outlet: "Airport", department: "Facilities", shift: "AM", owner: "Facilities", due: "Oct 20", status: "Scheduled", pass: null, temperature: null, photo: null, aiCheck: null, sop: "SOP-SAFE-07", escalated: false },
];

export const checklistAudits: ChecklistAudit[] = [
  { id: "A-31", type: "Food safety", outlet: "Downtown", date: "Oct 8", score: 94, failures: 2, openActions: 1, repeatPattern: "Cooler labeling" },
  { id: "A-30", type: "Brand standard", outlet: "Harbor", date: "Oct 5", score: 88, failures: 5, openActions: 3, repeatPattern: "Floor care" },
  { id: "A-29", type: "Hygiene", outlet: "Airport", date: "Sep 29", score: 76, failures: 9, openActions: 4, repeatPattern: "Fryer guard" },
];

export const correctiveActions: CorrectiveAction[] = [
  { id: "CA-88", issue: "Fryer guard missing", owner: "Marco Diaz", due: "Oct 14", status: "Escalated", evidence: "Photo verified" },
  { id: "CA-87", issue: "Walk-in labels faded", owner: "Alex Rivera", due: "Oct 13", status: "Open", evidence: "Photo submitted" },
  { id: "CA-86", issue: "Tile grout repair", owner: "Dana Cole", due: "Oct 10", status: "Closed", evidence: "Photo verified" },
];

export const checklistTraining = ["Fryer guard reset", "Cooler labeling", "Sanitizer concentration"];

export const equipmentAssets: EquipmentAsset[] = [
  { id: "EQ-01", name: "Walk-in compressor", category: "Refrigeration", outlet: "Downtown", location: "Kitchen", status: "Attention", warranty: "Mar 2027", contract: "Full service", installed: "2022", repeatFaults: 2, lastService: "Aug 14", decision: "Monitor" },
  { id: "EQ-02", name: "Reach-in freezer", category: "Refrigeration", outlet: "Downtown", location: "Kitchen", status: "Down", warranty: "Active", contract: "Emergency cover", installed: "2024", repeatFaults: 1, lastService: "Oct 2", decision: "Repair" },
  { id: "EQ-03", name: "Double fryer", category: "Cooking", outlet: "Airport", location: "Line", status: "Attention", warranty: "Expired", contract: "Time and parts", installed: "2018", repeatFaults: 5, lastService: "Sep 20", decision: "Replace candidate" },
  { id: "EQ-04", name: "Dish machine", category: "Warewash", outlet: "Harbor", location: "Back of house", status: "Running", warranty: "Jun 2026", contract: "Preventive", installed: "2023", repeatFaults: 0, lastService: "Sep 1", decision: "Retain" },
  { id: "EQ-05", name: "Combi oven", category: "Cooking", outlet: "Harbor", location: "Line", status: "Service due", warranty: "Active", contract: "Full service", installed: "2023", repeatFaults: 1, lastService: "Jul 18", decision: "Repair" },
];

export const temperatureSensors: TemperatureSensor[] = [
  { id: "TS-01", asset: "Walk-in compressor", location: "Downtown", reading: 2.4, min: 0, max: 4, unit: "°C", status: "Stable", trend: -0.2 },
  { id: "TS-02", asset: "Reach-in freezer", location: "Downtown", reading: -11.2, min: -18, max: -12, unit: "°C", status: "Alert", trend: 2.4 },
  { id: "TS-03", asset: "Bar cooler", location: "Harbor", reading: 3.6, min: 0, max: 4, unit: "°C", status: "Stable", trend: 0.3 },
  { id: "TS-04", asset: "Dessert case", location: "Airport", reading: 0, min: 0, max: 0, unit: "", status: "Offline", trend: 0 },
];

export const workOrders: WorkOrder[] = [
  { id: "WO-441", asset: "Reach-in freezer", issue: "Compressor short-cycling", owner: "Facilities", due: "Today", priority: "Emergency", status: "Escalated" },
  { id: "WO-440", asset: "Double fryer", issue: "Safety guard replacement", owner: "Marco Diaz", due: "Oct 14", priority: "High", status: "Open" },
  { id: "WO-439", asset: "Combi oven", issue: "Door gasket replacement", owner: "Service vendor", due: "Oct 17", priority: "Normal", status: "In repair" },
  { id: "WO-436", asset: "Dish machine", issue: "Quarterly preventive service", owner: "Service vendor", due: "Sep 30", priority: "Normal", status: "Closed" },
];

export const maintenanceTasks: MaintenanceTask[] = [
  { id: "M-101", asset: "Reach-in freezer", task: "Condenser coil clean", frequency: "Monthly", due: "Oct 12", status: "Overdue" },
  { id: "M-102", asset: "Double fryer", task: "Filter and oil check", frequency: "Weekly", due: "Oct 13", status: "Today" },
  { id: "M-103", asset: "Combi oven", task: "Door gasket inspection", frequency: "Quarterly", due: "Oct 17", status: "Scheduled" },
  { id: "M-104", asset: "Dish machine", task: "Delime wash arms", frequency: "Monthly", due: "Nov 1", status: "Scheduled" },
];

export const serviceRecords: ServiceRecord[] = [
  { id: "S-71", asset: "Double fryer", date: "Sep 20", fault: "Thermostat failure", cost: 680, downtime: "6 hr", result: "Repaired" },
  { id: "S-70", asset: "Reach-in freezer", date: "Oct 2", fault: "Fan motor noise", cost: 240, downtime: "2 hr", result: "Repaired" },
  { id: "S-69", asset: "Combi oven", date: "Jul 18", fault: "Door seal leak", cost: 410, downtime: "4 hr", result: "Repaired" },
  { id: "S-68", asset: "Dish machine", date: "Jun 9", fault: "Drain obstruction", cost: 175, downtime: "1 hr", result: "Repaired" },
];

export function money(value: number, digits = 0) {
  return value.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: digits, minimumFractionDigits: digits });
}

export function signedMoney(value: number, digits = 0) {
  return `${value < 0 ? "-" : "+"}${money(Math.abs(value), digits)}`;
}
