import InvoiceListUi from "./InvoiceList.ui";
import SalesExpensesUi from "./SalesExpenses.ui";

export default function AccountingPage() {
  return (
    <div className="min-h-screen w-full bg-white">
      <SalesExpensesUi />
      <InvoiceListUi />
    </div>
  );
}
