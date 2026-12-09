import EquipmentPage from "./EquipmentPage";
import StockPage from "./StockPage";

export default function InventoryPage() {
  return (
    <div className="space-y-8">
      <StockPage />
      <EquipmentPage />
    </div>
  );
}
