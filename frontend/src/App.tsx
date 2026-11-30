import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AppShell from "./components/AppShell";
import { ToastProvider } from "./components/ui";
import { I18nProvider } from "./lib/i18n";
import { ShopProvider } from "./lib/shop";
import CustomersPage from "./pages/Customers";
import DashboardPage from "./pages/Dashboard";
import ExpensesPage from "./pages/Expenses";
import HistoryPage from "./pages/History";
import InventoryPage from "./pages/Inventory";
import ReportsPage from "./pages/Reports";
import SalesPage from "./pages/Sales";
import SettingsPage from "./pages/Settings";
import VoicePage from "./pages/VoiceAssistant";

export default function App() {
  return (
    <I18nProvider>
      <ToastProvider>
        <ShopProvider>
          <BrowserRouter>
            <Routes>
              <Route element={<AppShell />}>
                <Route index element={<DashboardPage />} />
                <Route path="voice" element={<VoicePage />} />
                <Route path="sales" element={<SalesPage />} />
                <Route path="customers" element={<CustomersPage />} />
                <Route path="inventory" element={<InventoryPage />} />
                <Route path="expenses" element={<ExpensesPage />} />
                <Route path="reports" element={<ReportsPage />} />
                <Route path="history" element={<HistoryPage />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </ShopProvider>
      </ToastProvider>
    </I18nProvider>
  );
}
