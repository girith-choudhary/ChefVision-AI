export type AccountingStatus =
  | "Needs review"
  | "Approved"
  | "Published"
  | "Paid"
  | "Received"
  | "Pending"
  | "Scheduled"
  | "Partial"
  | "Sent"
  | "Connected";

export type AccountingTone = "emerald" | "sky" | "amber" | "rose" | "indigo" | "slate";

export type Supplier = {
  id: string;
  name: string;
  terms: string;
  contact: string;
  ordering: "—" | "Email" | "Portal" | "EDI";
  invoices: number;
  spend: number;
  onTime: number | null;
  priceIncreases: number | null;
};

export type SupplierItem = {
  supplierSku: string;
  supplierItem: string;
  ingredient: string;
  confidence: number;
  unit: string;
  suppliers: Array<{ name: string; unitPrice: number; change: number }>;
  priceHistory: Array<{ date: string; unitPrice: number }>;
};

export type InvoiceLine = {
  supplierSku: string;
  supplierItem: string;
  ingredient: string | null;
  confidence?: number;
  quantity: number;
  unit: string;
  unitPrice: number;
  previousUnitPrice: number | null;
  total: number;
  category: string;
  charge: "Goods" | "Freight" | "Tax" | "Fee";
  priceHistory: Array<{ date: string; unitPrice: number }>;
};

export type Invoice = {
  id: string;
  number: string;
  supplier: string;
  date: string;
  due: string;
  source: "—" | "Photo" | "PDF" | "Email" | "Integration";
  status: Extract<AccountingStatus, "Needs review" | "Approved" | "Published" | "Paid">;
  extraction: number | null;
  purchaseOrder: string | null;
  accountingSystem: string;
  notes: string | null;
  subtotal: number;
  tax: number;
  delivery: number;
  total: number;
  paidAmount: number;
  categorySummary: Array<{ category: string; amount: number }>;
  lines: InvoiceLine[];
};

export type OrderGuideLine = {
  supplierSku: string;
  supplierItem: string;
  ingredient: string;
  supplier: string;
  group: string;
  storage: string;
  onHand: number;
  par: number;
  desired: number;
  suggested: number;
  unit: string;
  unitPrice: number;
  change: number;
  priceHistory: Array<{ date: string; unitPrice: number }>;
};

export type PurchaseOrder = {
  id: string;
  number: string;
  supplier: string;
  date: string;
  expected: string;
  status: Extract<AccountingStatus, "Pending" | "Sent" | "Received" | "Approved">;
  outlet: string;
  vendorIntegration: string | null;
  invoice: string | null;
  amount: number;
  tax: number;
  delivery: number;
  lines: Array<Pick<OrderGuideLine, "supplierItem" | "ingredient" | "suggested" | "unit" | "unitPrice"> & { total: number }>;
};

export type Bill = {
  id: string;
  supplier: string;
  invoice: string;
  due: string;
  amount: number;
  paid: number;
  scheduled: string | null;
  status: Extract<AccountingStatus, "Pending" | "Scheduled" | "Partial" | "Paid">;
  method: "ACH" | "Card" | "Check";
};

export type LaborDay = {
  day: string;
  hours: number;
  overtime: number;
  laborCost: number;
  sales: number;
  foodCost: number;
};

export type LaborImport = {
  system: string;
  status: "Connected" | "Pending";
  lastImport: string;
  records: number;
};

export const accountingSuppliers: Supplier[] = [
  { id: "premium", name: "Premium Meats Co.", terms: "Net 30", contact: "orders@premiummeats.com", ordering: "EDI", invoices: 38, spend: 41840, onTime: 94, priceIncreases: 2 },
  { id: "farm", name: "Farm Fresh Produce", terms: "Net 14", contact: "AP — Sarah Lin", ordering: "Portal", invoices: 52, spend: 22610, onTime: 88, priceIncreases: 3 },
  { id: "coastal", name: "Coastal Seafood", terms: "Net 30", contact: "sales@coastalseafood.com", ordering: "Email", invoices: 24, spend: 30240, onTime: 79, priceIncreases: 1 },
];

export const supplierItems: SupplierItem[] = [
  {
    supplierSku: "PMC-8412", supplierItem: "Prime striploin", ingredient: "Prime striploin", confidence: 100, unit: "lb",
    suppliers: [{ name: "Premium Meats Co.", unitPrice: 24.8, change: 6.1 }, { name: "Coastal Seafood", unitPrice: 26.2, change: 0 }],
    priceHistory: [{ date: "Sep 2", unitPrice: 23.4 }, { date: "Oct 1", unitPrice: 24.1 }, { date: "Nov 1", unitPrice: 24.8 }],
  },
  {
    supplierSku: "FFP-2270", supplierItem: "Heirloom tomato", ingredient: "Heirloom tomatoes", confidence: 98, unit: "lb",
    suppliers: [{ name: "Farm Fresh Produce", unitPrice: 4.2, change: 12.0 }, { name: "Coastal Seafood", unitPrice: 4.75, change: 4.4 }],
    priceHistory: [{ date: "Sep 2", unitPrice: 3.75 }, { date: "Oct 1", unitPrice: 3.95 }, { date: "Nov 2", unitPrice: 4.2 }],
  },
  {
    supplierSku: "CS-1180", supplierItem: "Salmon fillet", ingredient: "Salmon fillet", confidence: 100, unit: "lb",
    suppliers: [{ name: "Coastal Seafood", unitPrice: 16.4, change: -2.4 }, { name: "Premium Meats Co.", unitPrice: 17.1, change: 0 }],
    priceHistory: [{ date: "Sep 2", unitPrice: 17.4 }, { date: "Oct 1", unitPrice: 16.8 }, { date: "Nov 4", unitPrice: 16.4 }],
  },
];

export const invoices: Invoice[] = [
  {
    id: "inv-2041", number: "INV-2041", supplier: "Premium Meats Co.", date: "Nov 1", due: "Nov 30", source: "PDF", status: "Paid", extraction: 98,
    purchaseOrder: "PO-1041", accountingSystem: "QuickBooks", notes: null, subtotal: 1180, tax: 81.4, delivery: 23, total: 1284.4, paidAmount: 1284.4,
    categorySummary: [{ category: "Meat & poultry", amount: 1261.4 }, { category: "Freight", amount: 23 }],
    lines: [
      { supplierSku: "PMC-8412", supplierItem: "Prime striploin", ingredient: "Prime striploin", confidence: 100, quantity: 18, unit: "lb", unitPrice: 24.8, previousUnitPrice: 23.4, total: 446.4, category: "Meat & poultry", charge: "Goods", priceHistory: [{ date: "Sep", unitPrice: 23.4 }, { date: "Oct", unitPrice: 24.1 }, { date: "Nov", unitPrice: 24.8 }] },
      { supplierSku: "PMC-8821", supplierItem: "Pork shoulder", ingredient: "Pork shoulder", confidence: 99, quantity: 40, unit: "lb", unitPrice: 5.2, previousUnitPrice: 5.2, total: 208, category: "Meat & poultry", charge: "Goods", priceHistory: [{ date: "Sep", unitPrice: 5.1 }, { date: "Oct", unitPrice: 5.2 }, { date: "Nov", unitPrice: 5.2 }] },
      { supplierSku: "PMC-9044", supplierItem: "Beef brisket", ingredient: "Beef brisket", confidence: 97, quantity: 25, unit: "lb", unitPrice: 8.55, previousUnitPrice: 7.9, total: 213.75, category: "Meat & poultry", charge: "Goods", priceHistory: [{ date: "Sep", unitPrice: 7.9 }, { date: "Oct", unitPrice: 8.2 }, { date: "Nov", unitPrice: 8.55 }] },
      { supplierSku: "PMC-FRT", supplierItem: "Cold chain freight", ingredient: null, confidence: 100, quantity: 1, unit: "charge", unitPrice: 23, previousUnitPrice: 18, total: 23, category: "Freight", charge: "Freight", priceHistory: [{ date: "Sep", unitPrice: 18 }, { date: "Oct", unitPrice: 20 }, { date: "Nov", unitPrice: 23 }] },
    ],
  },
  {
    id: "inv-2042", number: "INV-2042", supplier: "Farm Fresh Produce", date: "Nov 2", due: "Nov 16", source: "Photo", status: "Needs review", extraction: 87,
    purchaseOrder: "PO-1042", accountingSystem: "QuickBooks", notes: null, subtotal: 705, tax: 41.1, delivery: 16, total: 762.1, paidAmount: 0,
    categorySummary: [{ category: "Produce", amount: 705 }, { category: "Tax", amount: 41.1 }, { category: "Freight", amount: 16 }],
    lines: [
      { supplierSku: "FFP-2270", supplierItem: "Heirloom tomato", ingredient: "Heirloom tomatoes", confidence: 86, quantity: 35, unit: "lb", unitPrice: 4.2, previousUnitPrice: 3.75, total: 147, category: "Produce", charge: "Goods", priceHistory: [{ date: "Sep", unitPrice: 3.75 }, { date: "Oct", unitPrice: 3.95 }, { date: "Nov", unitPrice: 4.2 }] },
      { supplierSku: "FFP-3308", supplierItem: "Baby gem", ingredient: "Baby gem lettuce", confidence: 91, quantity: 24, unit: "case", unitPrice: 8.8, previousUnitPrice: 8.8, total: 211.2, category: "Produce", charge: "Goods", priceHistory: [{ date: "Sep", unitPrice: 8.6 }, { date: "Oct", unitPrice: 8.8 }, { date: "Nov", unitPrice: 8.8 }] },
      { supplierSku: "FFP-4112", supplierItem: "Squash 90 lb", ingredient: "Delicata squash", confidence: 78, quantity: 90, unit: "lb", unitPrice: 2.4, previousUnitPrice: 2.15, total: 216, category: "Produce", charge: "Goods", priceHistory: [{ date: "Sep", unitPrice: 2.15 }, { date: "Oct", unitPrice: 2.3 }, { date: "Nov", unitPrice: 2.4 }] },
    ],
  },
  {
    id: "inv-2043", number: "INV-2043", supplier: "Coastal Seafood", date: "Nov 4", due: "Dec 4", source: "Email", status: "Approved", extraction: 99,
    purchaseOrder: "PO-1043", accountingSystem: "QuickBooks", notes: null, subtotal: 1710, tax: 119.9, delivery: 35, total: 1864.9, paidAmount: 0,
    categorySummary: [{ category: "Seafood", amount: 1710 }, { category: "Tax", amount: 119.9 }, { category: "Freight", amount: 35 }],
    lines: [
      { supplierSku: "CS-1180", supplierItem: "Salmon fillet", ingredient: "Salmon fillet", confidence: 100, quantity: 60, unit: "lb", unitPrice: 16.4, previousUnitPrice: 16.8, total: 984, category: "Seafood", charge: "Goods", priceHistory: [{ date: "Sep", unitPrice: 17.4 }, { date: "Oct", unitPrice: 16.8 }, { date: "Nov", unitPrice: 16.4 }] },
      { supplierSku: "CS-1244", supplierItem: "Halibut", ingredient: "Halibut", confidence: 99, quantity: 30, unit: "lb", unitPrice: 18.8, previousUnitPrice: 17.4, total: 564, category: "Seafood", charge: "Goods", priceHistory: [{ date: "Sep", unitPrice: 17.4 }, { date: "Oct", unitPrice: 18.1 }, { date: "Nov", unitPrice: 18.8 }] },
      { supplierSku: "CS-1308", supplierItem: "Cold-water shrimp", ingredient: "Cold-water shrimp", confidence: 98, quantity: 22, unit: "lb", unitPrice: 7.4, previousUnitPrice: 7.4, total: 162.8, category: "Seafood", charge: "Goods", priceHistory: [{ date: "Sep", unitPrice: 7.2 }, { date: "Oct", unitPrice: 7.4 }, { date: "Nov", unitPrice: 7.4 }] },
    ],
  },
];

export const orderGuide: OrderGuideLine[] = [
  { supplierSku: "CS-1180", supplierItem: "Salmon fillet", ingredient: "Salmon fillet", supplier: "Coastal Seafood", group: "Seafood", storage: "Walk-in", onHand: 22, par: 40, desired: 45, suggested: 23, unit: "lb", unitPrice: 16.4, change: -2.4, priceHistory: [{ date: "Sep", unitPrice: 17.4 }, { date: "Oct", unitPrice: 16.8 }, { date: "Nov", unitPrice: 16.4 }] },
  { supplierSku: "FFP-2270", supplierItem: "Heirloom tomato", ingredient: "Heirloom tomatoes", supplier: "Farm Fresh Produce", group: "Produce", storage: "Walk-in", onHand: 29, par: 25, desired: 30, suggested: 0, unit: "lb", unitPrice: 4.2, change: 12, priceHistory: [{ date: "Sep", unitPrice: 3.75 }, { date: "Oct", unitPrice: 3.95 }, { date: "Nov", unitPrice: 4.2 }] },
  { supplierSku: "FFP-4112", supplierItem: "Delicata squash", ingredient: "Delicata squash", supplier: "Farm Fresh Produce", group: "Produce", storage: "Dry storage", onHand: 92, par: 70, desired: 70, suggested: 0, unit: "lb", unitPrice: 2.4, change: 4.3, priceHistory: [{ date: "Sep", unitPrice: 2.15 }, { date: "Oct", unitPrice: 2.3 }, { date: "Nov", unitPrice: 2.4 }] },
  { supplierSku: "DGS-101", supplierItem: "Cultured butter", ingredient: "Cultured butter", supplier: "Farm Fresh Produce", group: "Dairy", storage: "Walk-in", onHand: 26, par: 30, desired: 36, suggested: 10, unit: "lb", unitPrice: 7.2, change: 0, priceHistory: [{ date: "Sep", unitPrice: 7.1 }, { date: "Oct", unitPrice: 7.2 }, { date: "Nov", unitPrice: 7.2 }] },
  { supplierSku: "DGS-220", supplierItem: "Bread flour", ingredient: "Bread flour", supplier: "Farm Fresh Produce", group: "Dry goods", storage: "Dry storage", onHand: 104, par: 120, desired: 130, suggested: 26, unit: "lb", unitPrice: 1.05, change: 0, priceHistory: [{ date: "Sep", unitPrice: 1.05 }, { date: "Oct", unitPrice: 1.05 }, { date: "Nov", unitPrice: 1.05 }] },
];

export const purchaseOrders: PurchaseOrder[] = [
  {
    id: "po-1058", number: "PO-1058", supplier: "Farm Fresh Produce", date: "Nov 5", expected: "Nov 8", status: "Approved", outlet: "Downtown", vendorIntegration: "Farm portal", invoice: "INV-2042", amount: 542.75, tax: 11.75, delivery: 16,
    lines: [
      { supplierItem: "Cultured butter", ingredient: "Cultured butter", suggested: 30, unit: "lb", unitPrice: 7.2, total: 216 },
      { supplierItem: "Burrata", ingredient: "Burrata", suggested: 18, unit: "each", unitPrice: 6.4, total: 115.2 },
      { supplierItem: "Bread flour", ingredient: "Bread flour", suggested: 120, unit: "lb", unitPrice: 1.05, total: 126 },
    ],
  },
  {
    id: "po-1059", number: "PO-1059", supplier: "Coastal Seafood", date: "Nov 6", expected: "Nov 9", status: "Pending", outlet: "Harbor", vendorIntegration: "EDI", invoice: null, amount: 934.2, tax: 46.2, delivery: 18,
    lines: [
      { supplierItem: "Salmon fillet", ingredient: "Salmon fillet", suggested: 35, unit: "lb", unitPrice: 16.4, total: 574 },
      { supplierItem: "Cold-water shrimp", ingredient: "Cold-water shrimp", suggested: 28, unit: "lb", unitPrice: 7.4, total: 207.2 },
      { supplierItem: "Mussels", ingredient: "Mussels", suggested: 25, unit: "lb", unitPrice: 3.55, total: 88.75 },
    ],
  },
  {
    id: "po-1060", number: "PO-1060", supplier: "Farm Fresh Produce", date: "Nov 7", expected: "Nov 10", status: "Received", outlet: "Downtown", vendorIntegration: "Farm portal", invoice: "INV-2044", amount: 418.9, tax: 24.9, delivery: 6,
    lines: [
      { supplierItem: "Delicata squash", ingredient: "Delicata squash", suggested: 70, unit: "lb", unitPrice: 2.4, total: 168 },
      { supplierItem: "Baby gem", ingredient: "Baby gem lettuce", suggested: 16, unit: "case", unitPrice: 8.8, total: 140.8 },
      { supplierItem: "Thyme", ingredient: "Thyme", suggested: 10, unit: "lb", unitPrice: 7.9, total: 79.2 },
    ],
  },
];

export const bills: Bill[] = [
  { id: "bill-1041", supplier: "Premium Meats Co.", invoice: "INV-2041", due: "Nov 30", amount: 1284.4, paid: 642.2, scheduled: "Nov 28", status: "Partial", method: "ACH" },
  { id: "bill-1042", supplier: "Farm Fresh Produce", invoice: "INV-2042", due: "Nov 16", amount: 762.1, paid: 0, scheduled: "Nov 15", status: "Scheduled", method: "ACH" },
  { id: "bill-1043", supplier: "Coastal Seafood", invoice: "INV-2043", due: "Dec 4", amount: 1864.9, paid: 0, scheduled: null, status: "Pending", method: "Check" },
  { id: "bill-1044", supplier: "Farm Fresh Produce", invoice: "INV-2044", due: "Nov 10", amount: 418.9, paid: 418.9, scheduled: null, status: "Paid", method: "Card" },
];

export const laborImports: LaborImport[] = [
  { system: "Toast", status: "Connected", lastImport: "Today 06:10", records: 482 },
  { system: "7shifts", status: "Connected", lastImport: "Today 06:10", records: 468 },
  { system: "Paychex", status: "Pending", lastImport: "Yesterday 18:20", records: 0 },
];

export const laborDays: LaborDay[] = [
  { day: "Mon", hours: 132, overtime: 2, laborCost: 4210, sales: 16200, foodCost: 5350 },
  { day: "Tue", hours: 118, overtime: 0, laborCost: 3720, sales: 14850, foodCost: 4870 },
  { day: "Wed", hours: 146, overtime: 6, laborCost: 4980, sales: 17900, foodCost: 5840 },
  { day: "Thu", hours: 168, overtime: 9, laborCost: 6240, sales: 21500, foodCost: 6920 },
  { day: "Fri", hours: 224, overtime: 12, laborCost: 8640, sales: 28800, foodCost: 9110 },
  { day: "Sat", hours: 246, overtime: 18, laborCost: 9820, sales: 31400, foodCost: 10240 },
  { day: "Sun", hours: 182, overtime: 4, laborCost: 6880, sales: 22800, foodCost: 7280 },
];
