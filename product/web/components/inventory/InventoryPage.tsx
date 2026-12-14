import EquipmentPage from "./EquipmentPage";
import StockPage from "./StockPage";

export default function InventoryPage() {
  return (
    <div className="space-y-3">
      <StockPage />
      <EquipmentPage />
    </div>
  );
}
