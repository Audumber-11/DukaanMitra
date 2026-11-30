import { useState } from "react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowDownLeft,
  ArrowUpRight,
  Boxes,
  CalendarDays,
  Mic,
  Package,
  Plus,
  ReceiptText,
  ShoppingBag,
  TrendingUp,
  TriangleAlert,
  Users,
  Wallet,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../lib/api";
import { formatDate, formatMoney, formatQty, formatShortDate, formatTime, isToday, todayISO } from "../lib/format";
import { useApi } from "../lib/useApi";
import { useI18n } from "../lib/i18n";
import type { Dashboard, RecentTransaction } from "../lib/types";
import {
  Badge,
  Button,
  EmptyState,
  ErrorBanner,
  LoadingBlock,
  PageHeader,
  SectionCard,
  Segmented,
  StatCard,
  buttonClass,
  cn,
  useToast,
} from "../components/ui";

const CATEGORY_KEYS: Record<string, string> = {
  Electricity: "expenses.electricity",
  Rent: "expenses.rent",
  Transport: "expenses.transport",
  Packaging: "expenses.packaging",
  Other: "expenses.other",
};

export default function DashboardPage() {
  const { t, lang } = useI18n();
  const { notify } = useToast();
  const [selectedDate, setSelectedDate] = useState(todayISO());
  const [chartDays, setChartDays] = useState(7);
  const [seeding, setSeeding] = useState(false);

  const { data, loading, error, networkError, reload } = useApi<Dashboard>(
    () => api.get<Dashboard>(`/dashboard?date=${selectedDate}&chart_days=${chartDays}`),
    [selectedDate, chartDays],
  );

  const categoryLabel = (category?: string) =>
    t(CATEGORY_KEYS[category ?? ""] ?? "expenses.other");

  const loadDemo = async () => {
    setSeeding(true);
    try {
      await api.post("/settings/demo-data");
      notify(t("dashboard.demoLoaded"));
      reload();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setSeeding(false);
    }
  };

  const viewingToday = isToday(selectedDate);

  return (
    <div>
      <PageHeader
        title={t("dashboard.title")}
        subtitle={
          data
            ? `${t("dashboard.hello")}, ${data.shop.shop_name} · ${formatDate(selectedDate, lang)}`
            : t("dashboard.subtitle")
        }
        actions={
          <>
            <label className="relative">
              <CalendarDays className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-500" />
              <input
                type="date"
                value={selectedDate}
                onChange={(event) => setSelectedDate(event.target.value || todayISO())}
                className="h-11 rounded-xl border border-line bg-white pl-9 pr-3 text-sm font-medium text-ink-900 focus:border-brand-500 focus:outline-none"
                aria-label={t("common.date")}
              />
            </label>
            {!viewingToday ? (
              <Button variant="secondary" onClick={() => setSelectedDate(todayISO())}>
                {t("common.today")}
              </Button>
            ) : null}
          </>
        }
      />

      {networkError || error ? (
        <ErrorBanner
          message={error ?? ""}
          networkError={networkError}
          onRetry={reload}
          className="mb-4"
        />
      ) : null}

      {loading && !data ? <LoadingBlock /> : null}

      {data ? (
        <div className="space-y-4 sm:space-y-5">
          {data.demo_data_present ? (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-saffron-100 bg-saffron-50 px-3 py-2 text-xs text-saffron-700">
              <span>{t("dashboard.demoNotice")}</span>
              <Link to="/settings" className="font-semibold underline">
                {t("common.manage")}
              </Link>
            </div>
          ) : null}

          {!data.has_data ? (
            <SectionCard>
              <EmptyState
                icon={<ShoppingBag className="h-6 w-6" />}
                title={t("dashboard.emptyTitle")}
                body={t("dashboard.emptyBody")}
                action={
                  <>
                    <Link to="/inventory?new=1" className={buttonClass("primary", "md")}>
                      <Plus className="h-4 w-4" /> {t("dashboard.addFirstProduct")}
                    </Link>
                    <Button variant="soft" onClick={loadDemo} disabled={seeding}>
                      {seeding ? t("common.loading") : t("dashboard.loadDemo")}
                    </Button>
                  </>
                }
              />
            </SectionCard>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                <StatCard
                  label={viewingToday ? t("dashboard.todaysSales") : t("nav.sales")}
                  value={formatMoney(data.sales_total)}
                  hint={`${data.sales_count} ${t("dashboard.salesShort")}`}
                  icon={<ReceiptText className="h-4 w-4" />}
                  tone="brand"
                />
                <StatCard
                  label={t("dashboard.todaysExpenses")}
                  value={formatMoney(data.expenses_total)}
                  hint={`${data.expenses_count} ${t("common.entries")}`}
                  icon={<Wallet className="h-4 w-4" />}
                  tone="saffron"
                />
                <StatCard
                  label={t("dashboard.grossProfit")}
                  value={
                    data.gross_profit === null ? t("common.notAvailable") : formatMoney(data.gross_profit)
                  }
                  hint={
                    data.gross_profit === null
                      ? t("dashboard.profitUnavailableHint")
                      : t("reports.cogs") + `: ${formatMoney(data.cogs)}`
                  }
                  icon={<TrendingUp className="h-4 w-4" />}
                  tone={data.gross_profit === null ? "neutral" : "brand"}
                  badge={
                    data.profit_basis === "estimated" ? (
                      <Badge tone="saffron">{t("dashboard.profitEstimate")}</Badge>
                    ) : null
                  }
                />
                <StatCard
                  label={t("dashboard.outstanding")}
                  value={formatMoney(data.outstanding_total)}
                  hint={`${data.customers_with_dues} ${t("dashboard.customersWithDues")}`}
                  icon={<Users className="h-4 w-4" />}
                  tone={data.outstanding_total > 0 ? "saffron" : "neutral"}
                />
              </div>

              <div className="flex flex-wrap gap-2">
                <Link to="/sales?new=1" className={buttonClass("primary", "md")}>
                  <Plus className="h-4 w-4" /> {t("dashboard.newSale")}
                </Link>
                <Link to="/customers" className={buttonClass("secondary", "md")}>
                  <Users className="h-4 w-4" /> {t("dashboard.addUdhaar")}
                </Link>
                <Link to="/expenses?new=1" className={buttonClass("secondary", "md")}>
                  <Wallet className="h-4 w-4" /> {t("dashboard.addExpense")}
                </Link>
                <Link to="/voice" className={buttonClass("soft", "md")}>
                  <Mic className="h-4 w-4" /> {t("dashboard.talkNow")}
                </Link>
              </div>

              <div className="grid gap-4 lg:grid-cols-[1.35fr_1fr] sm:gap-5">
                <SectionCard
                  title={t("dashboard.salesTrend")}
                  action={
                    <Segmented
                      options={[
                        { value: "7", label: t("dashboard.last7") },
                        { value: "14", label: t("dashboard.last14") },
                        { value: "30", label: t("dashboard.last30") },
                      ]}
                      value={String(chartDays) as "7" | "14" | "30"}
                      onChange={(value) => setChartDays(Number(value))}
                    />
                  }
                  contentClassName="px-2 pb-3 pt-4 sm:px-3"
                >
                  <div className="h-[240px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.sales_chart} margin={{ top: 4, right: 8, left: -20, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e1e7e0" />
                        <XAxis
                          dataKey="date"
                          tickFormatter={(value: string) => formatShortDate(value, lang)}
                          tick={{ fontSize: 11, fill: "#5d6f66" }}
                          axisLine={false}
                          tickLine={false}
                          interval="preserveStartEnd"
                        />
                        <YAxis
                          tick={{ fontSize: 11, fill: "#5d6f66" }}
                          axisLine={false}
                          tickLine={false}
                          tickFormatter={(value: number) =>
                            value >= 1000 ? `${Math.round(value / 1000)}k` : String(value)
                          }
                        />
                        <Tooltip
                          formatter={(value: any) => formatMoney(Number(value))}
                          labelFormatter={(label: any) => formatDate(String(label), lang)}
                          contentStyle={{
                            borderRadius: 12,
                            border: "1px solid #e1e7e0",
                            fontSize: 12,
                            padding: "8px 10px",
                          }}
                        />
                        <Legend wrapperStyle={{ fontSize: 12 }} iconType="circle" iconSize={8} />
                        <Bar
                          dataKey="sales"
                          name={t("nav.sales")}
                          fill="#0f6b4c"
                          radius={[4, 4, 0, 0]}
                          maxBarSize={26}
                        />
                        <Bar
                          dataKey="expenses"
                          name={t("nav.expenses")}
                          fill="#d97b21"
                          radius={[4, 4, 0, 0]}
                          maxBarSize={26}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </SectionCard>

                <div className="space-y-4 sm:space-y-5">
                  <SectionCard
                    title={t("dashboard.lowStock")}
                    action={<Badge tone={data.low_stock_count > 0 ? "saffron" : "brand"}>{data.low_stock_count}</Badge>}
                    contentClassName="p-0"
                  >
                    {data.low_stock.length === 0 ? (
                      <p className="px-4 py-6 text-center text-sm text-ink-500">
                        {t("dashboard.lowStockEmpty")}
                      </p>
                    ) : (
                      <ul className="divide-y divide-line">
                        {data.low_stock.slice(0, 4).map((product) => (
                          <li key={product.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                            <div className="min-w-0">
                              <p className="truncate text-sm font-medium text-ink-900">{product.name}</p>
                              <p className="text-xs text-ink-500">
                                {product.category} · {t("dashboard.stockLeft")} {formatQty(product.stock_qty, product.unit)}
                              </p>
                            </div>
                            <TriangleAlert className="h-4 w-4 shrink-0 text-saffron-500" />
                          </li>
                        ))}
                      </ul>
                    )}
                    <div className="px-4 pb-3 pt-1">
                      <Link to="/inventory" className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700">
                        {t("nav.inventory")} <ArrowUpRight className="h-3.5 w-3.5" />
                      </Link>
                    </div>
                  </SectionCard>

                  <div className="grid grid-cols-3 gap-3">
                    <MiniStat
                      icon={<Package className="h-4 w-4" />}
                      label={t("dashboard.inventoryItems")}
                      value={String(data.inventory_items)}
                    />
                    <MiniStat
                      icon={<Boxes className="h-4 w-4" />}
                      label={t("dashboard.inventoryValue")}
                      value={formatMoney(data.inventory_value)}
                    />
                    <MiniStat
                      icon={<Users className="h-4 w-4" />}
                      label={t("nav.customers")}
                      value={String(data.customers_total)}
                    />
                  </div>
                </div>
              </div>

              <SectionCard
                title={t("dashboard.recentActivity")}
                action={
                  <Link
                    to="/sales"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700"
                  >
                    {t("common.viewAll")} <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                }
                contentClassName="p-0"
              >
                {data.recent_transactions.length === 0 ? (
                  <p className="px-4 py-8 text-center text-sm text-ink-500">
                    {t("dashboard.noActivity")}
                  </p>
                ) : (
                  <ul className="divide-y divide-line">
                    {data.recent_transactions.map((transaction) => (
                      <TransactionRow
                        key={transaction.key}
                        transaction={transaction}
                        lang={lang}
                        categoryLabel={categoryLabel}
                      />
                    ))}
                  </ul>
                )}
              </SectionCard>
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}

function MiniStat({ icon, label, value }: { icon: ReactNode; label: string; value: string }) {
  return (
    <div className="rounded-xl border border-line bg-white px-3 py-2.5">
      <span className="text-ink-500">{icon}</span>
      <p className="mt-1 truncate text-[13px] font-semibold tabular-nums text-ink-900">{value}</p>
      <p className="truncate text-[10px] text-ink-500">{label}</p>
    </div>
  );
}

function TransactionRow({
  transaction,
  lang,
  categoryLabel,
}: {
  transaction: RecentTransaction;
  lang: "mr" | "hi" | "en";
  categoryLabel: (category?: string) => string;
}) {
  const { t } = useI18n();
  const icon =
    transaction.kind === "sale" ? (
      <ReceiptText className="h-4 w-4" />
    ) : transaction.kind === "expense" ? (
      <Wallet className="h-4 w-4" />
    ) : transaction.kind === "repayment" ? (
      <ArrowDownLeft className="h-4 w-4" />
    ) : (
      <ArrowUpRight className="h-4 w-4" />
    );
  const tone =
    transaction.direction === "in"
      ? "bg-brand-50 text-brand-600"
      : transaction.direction === "out"
        ? "bg-saffron-50 text-saffron-600"
        : "bg-canvas text-ink-500";

  const title =
    transaction.kind === "sale"
      ? `${t("kind.kindSale")} #${transaction.ref_id}`
      : transaction.kind === "expense"
        ? `${t("kind.kindExpense")} · ${categoryLabel(transaction.category)}`
        : transaction.kind === "credit"
          ? `${t("kind.kindCredit")} · ${transaction.customer_name}`
          : `${t("kind.kindRepayment")} · ${transaction.customer_name}`;

  return (
    <li className="flex items-center gap-3 px-4 py-3">
      <span className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-xl", tone)}>
        {icon}
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-ink-900">{title}</p>
        <p className="truncate text-xs text-ink-500">
          {formatDate(transaction.date, lang)} · {formatTime(transaction.created_at, lang)}
          {transaction.source === "voice" ? ` · ${t("common.voiceBadge")}` : ""}
          {transaction.item_count ? ` · ${transaction.item_count} ${t("common.items")}` : ""}
        </p>
      </div>
      <div className="text-right">
        <p
          className={cn(
            "text-sm font-semibold tabular-nums",
            transaction.status === "cancelled"
              ? "text-ink-300 line-through"
              : transaction.direction === "in"
                ? "text-brand-700"
                : "text-ink-900",
          )}
        >
          {transaction.direction === "out" ? "−" : transaction.direction === "in" ? "+" : ""}
          {formatMoney(transaction.amount)}
        </p>
        {transaction.status === "cancelled" ? (
          <Badge tone="danger">{t("sales.cancelled")}</Badge>
        ) : null}
      </div>
    </li>
  );
}
