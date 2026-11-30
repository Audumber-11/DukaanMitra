import { useState } from "react";
import { Volume2 } from "lucide-react";
import { api } from "../lib/api";
import { formatMoney, formatQty, monthISO, todayISO } from "../lib/format";
import { useApi } from "../lib/useApi";
import { useI18n } from "../lib/i18n";
import { isSpeechSynthesisSupported, speak } from "../lib/speech";
import type { ReportResponse } from "../lib/types";
import {
  Badge,
  Button,
  DataRow,
  EmptyState,
  ErrorBanner,
  LoadingBlock,
  PageHeader,
  SectionCard,
  Segmented,
  StatCard,
} from "../components/ui";

const CATEGORY_KEYS: Record<string, string> = {
  Electricity: "expenses.electricity",
  Rent: "expenses.rent",
  Transport: "expenses.transport",
  Packaging: "expenses.packaging",
  "Employee salary": "expenses.salary",
  Salary: "expenses.salary",
  Maintenance: "expenses.maintenance",
  Other: "expenses.other",
};

type Mode = "daily" | "weekly" | "monthly";

export default function ReportsPage() {
  const { t, lang } = useI18n();
  const [mode, setMode] = useState<Mode>("daily");
  const [day, setDay] = useState(todayISO());
  const [month, setMonth] = useState(monthISO());
  const ttsSupported = isSpeechSynthesisSupported();

  const { data, loading, error, networkError, reload } = useApi<ReportResponse>(
    () =>
      mode === "daily"
        ? api.get<ReportResponse>(`/reports/daily?date=${day}&language=${lang}`)
        : mode === "weekly"
          ? api.get<ReportResponse>(`/reports/weekly?date=${day}&language=${lang}`)
          : api.get<ReportResponse>(`/reports/monthly?month=${month}&language=${lang}`),
    [mode, day, month, lang],
  );

  const summary = data?.summary;
  const profitBadge =
    summary?.profit_basis === "exact"
      ? { tone: "brand" as const, label: t("reports.profitBasisExact") }
      : summary?.profit_basis === "estimated"
        ? { tone: "saffron" as const, label: t("reports.profitBasisEstimated") }
        : { tone: "neutral" as const, label: t("reports.profitBasisUnavailable") };
  const topProduct = summary?.top_products?.[0];

  return (
    <div>
      <PageHeader
        title={t("reports.title")}
        subtitle={t("reports.subtitle")}
        actions={
          <Segmented
            options={[
              { value: "daily", label: t("reports.daily") },
              { value: "weekly", label: t("reports.weekly") },
              { value: "monthly", label: t("reports.monthly") },
            ]}
            value={mode}
            onChange={setMode}
          />
        }
      />

      <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center">
        {mode === "monthly" ? (
          <input
            type="month"
            value={month}
            onChange={(event) => setMonth(event.target.value || monthISO())}
            aria-label={t("reports.selectMonth")}
            className="h-11 rounded-xl border border-line bg-white px-3 text-sm font-medium text-ink-900 focus:border-brand-500 focus:outline-none"
          />
        ) : (
          <input
            type="date"
            value={day}
            onChange={(event) => setDay(event.target.value || todayISO())}
            aria-label={mode === "weekly" ? t("reports.weekOf") : t("reports.selectDate")}
            className="h-11 rounded-xl border border-line bg-white px-3 text-sm font-medium text-ink-900 focus:border-brand-500 focus:outline-none"
          />
        )}
        {data ? <p className="text-sm text-ink-500">{data.date_label}</p> : null}
      </div>

      {networkError || error ? (
        <ErrorBanner message={error ?? ""} networkError={networkError} onRetry={reload} className="mb-4" />
      ) : null}

      {loading && !data ? <LoadingBlock /> : null}

      {data && summary ? (
        <div className="space-y-4 sm:space-y-5">
          {summary.sales_count === 0 ? (
            <div className="rounded-xl border border-line bg-white px-4 py-3 text-sm text-ink-500">
              {t("reports.noSalesInPeriod")}
            </div>
          ) : null}

          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard
              label={t("reports.salesRevenue")}
              value={formatMoney(summary.sales_total)}
              hint={`${summary.sales_count} ${t("dashboard.salesShort")}`}
            />
            <StatCard
              label={t("reports.collected")}
              value={formatMoney(summary.collected_total)}
              tone="info"
            />
            <StatCard
              label={t("reports.expensesTotal")}
              value={formatMoney(summary.expenses_total)}
              tone="saffron"
            />
            <StatCard
              label={t("reports.netOperating")}
              value={summary.net_profit === null ? t("common.notAvailable") : formatMoney(summary.net_profit)}
              tone={
                summary.net_profit === null
                  ? "neutral"
                  : summary.net_profit >= 0
                    ? "brand"
                    : "danger"
              }
              badge={<Badge tone={profitBadge.tone}>{profitBadge.label}</Badge>}
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-[1.1fr_0.9fr] sm:gap-5">
            <SectionCard
              title={t("reports.narrative")}
              action={
                ttsSupported ? (
                  <Button variant="soft" size="sm" onClick={() => speak(data.narrative, lang)}>
                    <Volume2 className="h-4 w-4" /> {t("reports.speakSummary")}
                  </Button>
                ) : null
              }
            >
              <p className="whitespace-pre-line text-[15px] leading-relaxed text-ink-700">
                {data.narrative}
              </p>
            </SectionCard>

            <SectionCard title={t("reports.summary")}>
              <div className="divide-y divide-line/60">
                <DataRow label={t("reports.salesRevenue")} value={formatMoney(summary.sales_total)} />
                <DataRow label={t("reports.cashReceived")} value={formatMoney(summary.cash_received)} />
                <DataRow
                  label={t("reports.digitalReceived")}
                  value={formatMoney(summary.digital_received)}
                />
                <DataRow label={t("reports.creditSales")} value={formatMoney(summary.credit_sales)} />
                <DataRow label={t("reports.cogs")} value={formatMoney(summary.cogs)} />
                <DataRow
                  label={t("dashboard.grossProfit")}
                  value={
                    summary.gross_profit === null
                      ? t("common.notAvailable")
                      : formatMoney(summary.gross_profit)
                  }
                  strong
                />
                <DataRow label={t("reports.expensesTotal")} value={formatMoney(summary.expenses_total)} />
                <DataRow
                  label={t("reports.netOperating")}
                  value={summary.net_profit === null ? t("common.notAvailable") : formatMoney(summary.net_profit)}
                  strong
                />
                <DataRow label={t("reports.transactions")} value={String(summary.transaction_count)} />
                <DataRow label={t("reports.creditGiven")} value={formatMoney(summary.credit_given)} />
                <DataRow label={t("reports.repayments")} value={formatMoney(summary.repayments)} />
                <DataRow label={t("reports.outstanding")} value={formatMoney(summary.outstanding_total)} />
                <DataRow
                  label={t("dashboard.customersWithDues")}
                  value={String(summary.customers_with_dues)}
                />
                <DataRow label={t("reports.inventoryValue")} value={formatMoney(summary.inventory_value)} />
                <DataRow
                  label={t("reports.topProduct")}
                  value={
                    topProduct
                      ? `${topProduct.product_name} · ${formatQty(topProduct.quantity, topProduct.unit)}`
                      : t("common.none")
                  }
                />
              </div>
            </SectionCard>
          </div>

          <div className="grid gap-4 lg:grid-cols-[1.15fr_0.85fr] sm:gap-5">
            <SectionCard title={t("reports.salesByProduct")} contentClassName="p-0">
              {summary.sales_by_product.length === 0 ? (
                <EmptyState
                  icon={<Volume2 className="h-5 w-5" />}
                  title={t("reports.noSalesInPeriod")}
                  body={t("sales.totalOnlyHint")}
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-line text-left text-xs text-ink-500">
                        <th className="px-4 py-2.5 font-medium">{t("inventory.productName")}</th>
                        <th className="px-4 py-2.5 text-right font-medium">{t("reports.qtySold")}</th>
                        <th className="px-4 py-2.5 text-right font-medium">{t("reports.revenue")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.sales_by_product.map((row) => (
                        <tr key={`${row.product_name}-${row.unit}`} className="border-b border-line/60 last:border-0">
                          <td className="px-4 py-2.5 font-medium text-ink-900">{row.product_name}</td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {formatQty(row.quantity, row.unit)}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums">
                            {formatMoney(row.revenue)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </SectionCard>

            <SectionCard title={t("reports.expenseBreakdown")}>
              {summary.expenses_by_category.length === 0 ? (
                <p className="py-3 text-center text-sm text-ink-500">{t("common.none")}</p>
              ) : (
                <ul className="space-y-3">
                  {summary.expenses_by_category.map((row) => {
                    const percent =
                      summary.expenses_total > 0
                        ? Math.round((row.total / summary.expenses_total) * 100)
                        : 0;
                    return (
                      <li key={row.category}>
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-medium text-ink-700">
                            {t(CATEGORY_KEYS[row.category] ?? "expenses.other")}
                          </span>
                          <span className="tabular-nums text-ink-500">{formatMoney(row.total)}</span>
                        </div>
                        <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-canvas">
                          <div
                            className="h-full rounded-full bg-saffron-500"
                            style={{ width: `${Math.max(percent, 3)}%` }}
                          />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </SectionCard>
          </div>

          <p className="px-1 text-[11px] leading-relaxed text-ink-500">{t("reports.accountingNote")}</p>
        </div>
      ) : null}
    </div>
  );
}
