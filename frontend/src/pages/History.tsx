import { useEffect, useMemo, useState } from "react";
import { ArrowDownLeft, ArrowUpRight, Eye, History as HistoryIcon } from "lucide-react";
import { api } from "../lib/api";
import { formatDate, formatMoney, formatQty, formatTime, todayISO } from "../lib/format";
import { useApi } from "../lib/useApi";
import { useI18n } from "../lib/i18n";
import type {
  CustomerListResponse,
  HistoryItem,
  HistoryResponse,
  HistoryType,
  ProductListResponse,
  Sale,
} from "../lib/types";
import {
  Badge,
  Button,
  DataRow,
  EmptyState,
  ErrorBanner,
  LoadingBlock,
  Modal,
  PageHeader,
  SectionCard,
  Segmented,
  Select,
  StatCard,
  cn,
} from "../components/ui";

type Period = "today" | "yesterday" | "week" | "month" | "all";

const TYPE_KEYS: Record<HistoryType, string> = {
  sale: "history.typeSale",
  credit: "history.typeCredit",
  repayment: "history.typeRepayment",
  stock_purchase: "history.typeStockPurchase",
  stock_adjustment: "history.typeStockAdjustment",
  expense: "history.typeExpense",
};

const TYPE_TONES: Record<HistoryType, "brand" | "info" | "saffron" | "neutral" | "danger"> = {
  sale: "brand",
  credit: "saffron",
  repayment: "info",
  stock_purchase: "neutral",
  stock_adjustment: "neutral",
  expense: "danger",
};

const SOURCE_KEYS: Record<string, string> = {
  voice: "history.sourceVoice",
  manual: "history.sourceManual",
  demo: "history.sourceDemo",
};

const PAYMENT_KEYS: Record<string, string> = {
  paid: "sales.paid",
  partial: "sales.partial",
  unpaid: "sales.unpaid",
};

export default function HistoryPage() {
  const { t, lang } = useI18n();
  const [period, setPeriod] = useState<Period>("month");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [type, setType] = useState("");
  const [paymentStatus, setPaymentStatus] = useState("");
  const [source, setSource] = useState("");
  const [customerId, setCustomerId] = useState("");
  const [productId, setProductId] = useState("");
  const [detail, setDetail] = useState<HistoryItem | null>(null);

  const query = useMemo(() => {
    const params = new URLSearchParams({ limit: "150" });
    if (fromDate || toDate) {
      if (fromDate) params.set("from_date", fromDate);
      if (toDate) params.set("to_date", toDate);
    } else if (period !== "all") {
      params.set("period", period);
    }
    if (type) params.set("types", type);
    if (paymentStatus) params.set("payment_status", paymentStatus);
    if (source) params.set("source", source);
    if (customerId) params.set("customer_id", customerId);
    if (productId) params.set("product_id", productId);
    return params.toString();
  }, [period, fromDate, toDate, type, paymentStatus, source, customerId, productId]);

  const { data, loading, error, networkError, reload } = useApi<HistoryResponse>(
    () => api.get<HistoryResponse>(`/history?${query}`),
    [query],
  );
  const customers = useApi<CustomerListResponse>(() => api.get<CustomerListResponse>("/customers"), []);
  const products = useApi<ProductListResponse>(() => api.get<ProductListResponse>("/products"), []);

  const resetRange = (next: Period) => {
    setPeriod(next);
    setFromDate("");
    setToDate("");
  };

  return (
    <div>
      <PageHeader title={t("history.title")} subtitle={t("history.subtitle")} />

      <div className="mb-3 space-y-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <Segmented
            options={[
              { value: "today", label: t("history.today") },
              { value: "yesterday", label: t("history.yesterday") },
              { value: "week", label: t("history.week") },
              { value: "month", label: t("history.month") },
              { value: "all", label: t("history.all") },
            ]}
            value={period}
            onChange={resetRange}
          />
          <div className="flex items-center gap-2">
            <label className="flex items-center gap-1.5 text-xs text-ink-500">
              {t("history.from")}
              <input
                type="date"
                value={fromDate}
                max={toDate || todayISO()}
                onChange={(event) => {
                  setFromDate(event.target.value);
                  setPeriod("all");
                }}
                className="h-9 rounded-lg border border-line bg-white px-2 text-xs font-medium text-ink-900"
              />
            </label>
            <label className="flex items-center gap-1.5 text-xs text-ink-500">
              {t("history.to")}
              <input
                type="date"
                value={toDate}
                min={fromDate || undefined}
                max={todayISO()}
                onChange={(event) => {
                  setToDate(event.target.value);
                  setPeriod("all");
                }}
                className="h-9 rounded-lg border border-line bg-white px-2 text-xs font-medium text-ink-900"
              />
            </label>
            {fromDate || toDate ? (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setFromDate("");
                  setToDate("");
                  setPeriod("month");
                }}
              >
                {t("common.cancel")}
              </Button>
            ) : null}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
          <Select value={type} onChange={(event) => setType(event.target.value)} aria-label={t("history.type")}>
            <option value="">{t("history.allTypes")}</option>
            {(Object.keys(TYPE_KEYS) as HistoryType[]).map((option) => (
              <option key={option} value={option}>
                {t(TYPE_KEYS[option])}
              </option>
            ))}
          </Select>
          <Select
            value={paymentStatus}
            onChange={(event) => setPaymentStatus(event.target.value)}
            aria-label={t("history.paymentStatus")}
          >
            <option value="">{t("history.allPayments")}</option>
            <option value="paid">{t("sales.paid")}</option>
            <option value="partial">{t("sales.partial")}</option>
            <option value="unpaid">{t("sales.unpaid")}</option>
          </Select>
          <Select value={source} onChange={(event) => setSource(event.target.value)} aria-label={t("history.source")}>
            <option value="">{t("history.allSources")}</option>
            <option value="voice">{t("history.sourceVoice")}</option>
            <option value="manual">{t("history.sourceManual")}</option>
            <option value="demo">{t("history.sourceDemo")}</option>
          </Select>
          <Select
            value={customerId}
            onChange={(event) => setCustomerId(event.target.value)}
            aria-label={t("history.customer")}
          >
            <option value="">{t("history.allCustomers")}</option>
            {(customers.data?.items ?? []).map((option) => (
              <option key={option.id} value={option.id}>
                {option.name}
              </option>
            ))}
          </Select>
          <Select
            value={productId}
            onChange={(event) => setProductId(event.target.value)}
            aria-label={t("history.product")}
          >
            <option value="">{t("history.allProducts")}</option>
            {(products.data?.items ?? []).map((option) => (
              <option key={option.id} value={option.id}>
                {option.name}
              </option>
            ))}
          </Select>
        </div>
      </div>

      {networkError || error ? (
        <ErrorBanner message={error ?? ""} networkError={networkError} onRetry={reload} className="mb-4" />
      ) : null}

      <div className="mb-4 grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-5">
        <StatCard label={t("history.sales")} value={formatMoney(data?.totals.sales ?? 0)} />
        <StatCard
          label={t("history.expenses")}
          value={formatMoney(data?.totals.expenses ?? 0)}
          tone="saffron"
        />
        <StatCard
          label={t("history.creditGiven")}
          value={formatMoney(data?.totals.credit_given ?? 0)}
          tone="info"
        />
        <StatCard
          label={t("history.repayments")}
          value={formatMoney(data?.totals.repayments ?? 0)}
          tone="brand"
        />
        <StatCard
          label={t("history.stockPurchases")}
          value={formatMoney(data?.totals.stock_purchases ?? 0)}
          tone="neutral"
          className="col-span-2 sm:col-span-1"
        />
      </div>

      <SectionCard
        title={t("history.title")}
        action={
          data ? (
            <span className="text-xs text-ink-500">
              {t("history.showing")} {data.count} {t("history.of")} {data.total}
            </span>
          ) : null
        }
        contentClassName="p-0"
      >
        {loading && !data ? (
          <LoadingBlock />
        ) : (data?.items.length ?? 0) === 0 ? (
          <EmptyState
            icon={<HistoryIcon className="h-6 w-6" />}
            title={t("history.noEntries")}
            body={t("voice.noConfirmNeeded")}
          />
        ) : (
          <ul className="divide-y divide-line">
            {data?.items.map((item) => (
              <li key={item.key} className="flex items-start gap-2 px-4 py-3">
                <span
                  className={cn(
                    "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg",
                    item.direction === "in"
                      ? "bg-brand-50 text-brand-700"
                      : item.direction === "out"
                        ? "bg-saffron-50 text-saffron-700"
                        : "bg-canvas text-ink-500",
                  )}
                >
                  {item.direction === "in" ? (
                    <ArrowDownLeft className="h-4 w-4" />
                  ) : (
                    <ArrowUpRight className="h-4 w-4" />
                  )}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <p className="text-sm font-semibold text-ink-900">{item.title}</p>
                    <Badge tone={TYPE_TONES[item.type]}>{t(TYPE_KEYS[item.type])}</Badge>
                    {item.payment_status ? (
                      <Badge tone={item.payment_status === "paid" ? "brand" : item.payment_status === "partial" ? "saffron" : "danger"}>
                        {t(PAYMENT_KEYS[item.payment_status])}
                      </Badge>
                    ) : null}
                    {item.source === "voice" ? <Badge tone="info">{t("history.sourceVoice")}</Badge> : null}
                  </div>
                  <p className="mt-0.5 truncate text-xs text-ink-500">
                    {item.subtitle}
                    {item.type === "stock_purchase" && item.quantity !== null
                      ? ` · ${formatQty(item.quantity, item.unit ?? undefined)}`
                      : ""}
                  </p>
                  <p className="mt-0.5 text-[11px] text-ink-300">
                    {formatDate(item.date, lang)} · {formatTime(item.created_at, lang)}
                    {item.source !== "voice" ? ` · ${t(SOURCE_KEYS[item.source] ?? "history.sourceManual")}` : ""}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <span
                    className={cn(
                      "text-sm font-semibold tabular-nums",
                      item.direction === "in"
                        ? "text-brand-700"
                        : item.direction === "out"
                          ? "text-ink-900"
                          : "text-ink-500",
                    )}
                  >
                    {item.direction === "in" ? "+" : item.direction === "out" ? "−" : ""}
                    {item.amount === null ? "—" : formatMoney(item.amount)}
                  </span>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={t("history.details")}
                    onClick={() => setDetail(item)}
                  >
                    <Eye className="h-4 w-4" />
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>

      <HistoryDetail item={detail} onClose={() => setDetail(null)} />
    </div>
  );
}

function HistoryDetail({ item, onClose }: { item: HistoryItem | null; onClose: () => void }) {
  const { t, lang } = useI18n();
  const [sale, setSale] = useState<Sale | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!item?.sale_id) {
      setSale(null);
      return;
    }
    let active = true;
    setLoading(true);
    api
      .get<Sale>(`/sales/${item.sale_id}`)
      .then((value) => {
        if (active) setSale(value);
      })
      .catch(() => {
        if (active) setSale(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [item?.sale_id]);

  return (
    <Modal
      open={Boolean(item)}
      onClose={onClose}
      title={t("history.details")}
      description={item ? `${item.title} · ${formatDate(item.date, lang)}` : undefined}
      size="md"
    >
      {item ? (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge tone={TYPE_TONES[item.type]}>{t(TYPE_KEYS[item.type])}</Badge>
            {item.payment_status ? (
              <Badge tone={item.payment_status === "paid" ? "brand" : item.payment_status === "partial" ? "saffron" : "danger"}>
                {t(PAYMENT_KEYS[item.payment_status])}
              </Badge>
            ) : null}
            <Badge tone="neutral">
              {t(SOURCE_KEYS[item.source] ?? "history.sourceManual")}
            </Badge>
            {item.status === "cancelled" ? <Badge tone="danger">{t("sales.cancelled")}</Badge> : null}
          </div>

          <div className="divide-y divide-line/60">
            <DataRow label={t("common.total")} value={item.amount === null ? "—" : formatMoney(item.amount)} strong />
            {item.paid !== null ? <DataRow label={t("history.paid")} value={formatMoney(item.paid)} /> : null}
            {item.credit !== null ? <DataRow label={t("history.credit")} value={formatMoney(item.credit)} /> : null}
            <DataRow
              label={t("common.customer")}
              value={item.customer_name ?? t("sales.walkIn")}
            />
            {item.product_name ? (
              <DataRow
                label={t("common.product")}
                value={`${item.product_name}${
                  item.quantity !== null ? ` · ${formatQty(item.quantity, item.unit ?? undefined)}` : ""
                }`}
              />
            ) : null}
            {item.payment_method ? (
              <DataRow label={t("sales.paymentMethod")} value={item.payment_method} />
            ) : null}
            <DataRow label={t("common.date")} value={formatDate(item.date, lang)} />
            <DataRow
              label={t("common.time")}
              value={formatTime(item.created_at, lang)}
            />
            <DataRow label="ID" value={`${item.type}-${item.ref_id}`} />
          </div>

          {loading ? <LoadingBlock /> : null}

          {sale && sale.items.length > 0 ? (
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-500">
                {t("voice.items")}
              </p>
              <table className="w-full text-sm">
                <tbody>
                  {sale.items.map((line) => (
                    <tr key={line.id} className="border-b border-line/60">
                      <td className="py-1.5 pr-2">{line.product_name}</td>
                      <td className="py-1.5 pr-2 text-right tabular-nums text-ink-500">
                        {formatQty(line.quantity, line.unit)}
                      </td>
                      <td className="py-1.5 text-right font-medium tabular-nums">
                        {formatMoney(line.line_total)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}

          {sale && sale.payments.length > 0 ? (
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-500">
                {t("history.paymentBreakdown")}
              </p>
              <div className="divide-y divide-line/60">
                {sale.payments.map((payment) => (
                  <DataRow key={payment.id} label={payment.method} value={formatMoney(payment.amount)} />
                ))}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </Modal>
  );
}
