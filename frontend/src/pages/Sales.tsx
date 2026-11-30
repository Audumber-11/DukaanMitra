import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Eye, Mic, Plus, ReceiptText, Trash2, X } from "lucide-react";
import { api } from "../lib/api";
import { formatDate, formatMoney, formatQty, formatTime, todayISO } from "../lib/format";
import { useApi } from "../lib/useApi";
import { useI18n } from "../lib/i18n";
import type {
  Customer,
  CustomerListResponse,
  Product,
  ProductListResponse,
  Sale,
  SaleListResponse,
} from "../lib/types";
import {
  Badge,
  Button,
  ConfirmDialog,
  DataRow,
  EmptyState,
  ErrorBanner,
  Field,
  Input,
  LoadingBlock,
  Modal,
  PageHeader,
  SectionCard,
  Segmented,
  Select,
  StatCard,
  Textarea,
  cn,
  useToast,
} from "../components/ui";

type StatusFilter = "all" | "completed" | "cancelled";
type Mode = "items" | "total";

interface DraftLine {
  key: string;
  productId: string;
  quantity: string;
  price: string;
}

const newLine = (): DraftLine => ({
  key: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
  productId: "",
  quantity: "1",
  price: "",
});

export default function SalesPage() {
  const { t, lang } = useI18n();
  const { notify } = useToast();
  const [params, setParams] = useSearchParams();
  const [date, setDate] = useState(todayISO());
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [formOpen, setFormOpen] = useState(false);
  const [viewing, setViewing] = useState<Sale | null>(null);
  const [cancelTarget, setCancelTarget] = useState<Sale | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Sale | null>(null);
  const [actionBusy, setActionBusy] = useState(false);

  const { data, loading, error, networkError, reload } = useApi<SaleListResponse>(
    () =>
      api.get<SaleListResponse>(
        `/sales?date=${date}${statusFilter !== "all" ? `&status=${statusFilter}` : ""}`,
      ),
    [date, statusFilter],
  );
  const products = useApi<ProductListResponse>(() => api.get<ProductListResponse>("/products"), []);
  const customers = useApi<CustomerListResponse>(
    () => api.get<CustomerListResponse>("/customers"),
    [],
  );

  useEffect(() => {
    if (params.get("new") === "1") {
      setFormOpen(true);
      const next = new URLSearchParams(params);
      next.delete("new");
      setParams(next, { replace: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const cancelSale = async () => {
    if (!cancelTarget) return;
    setActionBusy(true);
    try {
      await api.post(`/sales/${cancelTarget.id}/cancel`);
      notify(t("sales.saleCancelled"));
      setCancelTarget(null);
      reload();
      products.reload();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setActionBusy(false);
    }
  };

  const deleteSale = async () => {
    if (!deleteTarget) return;
    setActionBusy(true);
    try {
      await api.del(`/sales/${deleteTarget.id}`);
      notify(t("sales.saleDeleted"));
      setDeleteTarget(null);
      reload();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setActionBusy(false);
    }
  };

  return (
    <div>
      <PageHeader
        title={t("sales.title")}
        subtitle={t("sales.subtitle")}
        actions={
          <Button onClick={() => setFormOpen(true)}>
            <Plus className="h-4 w-4" /> {t("sales.newSale")}
          </Button>
        }
      />

      <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
        <StatCard
          label={t("sales.summaryRevenue")}
          value={formatMoney(data?.totals.revenue ?? 0)}
          hint={`${data?.totals.sales_count ?? 0} ${t("sales.summaryCount")}`}
          icon={<ReceiptText className="h-4 w-4" />}
        />
        <StatCard
          label={t("sales.collected")}
          value={formatMoney(data?.totals.collected ?? 0)}
          tone="info"
        />
        <StatCard
          label={t("sales.creditSales")}
          value={formatMoney(data?.totals.credit ?? 0)}
          tone="saffron"
          className="col-span-2 sm:col-span-1"
        />
      </div>

      <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <input
          type="date"
          value={date}
          onChange={(event) => setDate(event.target.value || todayISO())}
          aria-label={t("sales.saleDate")}
          className="h-11 rounded-xl border border-line bg-white px-3 text-sm font-medium text-ink-900 focus:border-brand-500 focus:outline-none"
        />
        <Segmented
          options={[
            { value: "all", label: t("sales.filterAll") },
            { value: "completed", label: t("sales.completed") },
            { value: "cancelled", label: t("sales.cancelled") },
          ]}
          value={statusFilter}
          onChange={setStatusFilter}
        />
      </div>

      {networkError || error ? (
        <ErrorBanner message={error ?? ""} networkError={networkError} onRetry={reload} className="mb-4" />
      ) : null}

      <SectionCard title={t("sales.history")} contentClassName="p-0">
        {loading && !data ? (
          <LoadingBlock />
        ) : (data?.items.length ?? 0) === 0 ? (
          <EmptyState
            icon={<ReceiptText className="h-6 w-6" />}
            title={t("sales.noSales")}
            body={t("sales.totalOnlyHint")}
            action={
              <Button onClick={() => setFormOpen(true)}>
                <Plus className="h-4 w-4" /> {t("sales.newSale")}
              </Button>
            }
          />
        ) : (
          <ul className="divide-y divide-line">
            {data?.items.map((sale) => (
              <li key={sale.id} className="flex items-start gap-2 px-4 py-3">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <p
                      className={cn(
                        "text-base font-semibold tabular-nums",
                        sale.status === "cancelled" ? "text-ink-300 line-through" : "text-ink-900",
                      )}
                    >
                      {formatMoney(sale.total_amount)}
                    </p>
                    {sale.status === "cancelled" ? (
                      <Badge tone="danger">{t("sales.cancelled")}</Badge>
                    ) : null}
                    {sale.source === "voice" ? (
                      <Badge tone="info">
                        <Mic className="h-3 w-3" /> {t("common.voiceBadge")}
                      </Badge>
                    ) : sale.source === "demo" ? (
                      <Badge tone="neutral">{t("common.demoBadge")}</Badge>
                    ) : null}
                    <Badge
                      tone={
                        sale.payment_status === "paid"
                          ? "brand"
                          : sale.payment_status === "partial"
                            ? "saffron"
                            : "danger"
                      }
                    >
                      {sale.payment_status === "paid"
                        ? t("sales.paid")
                        : sale.payment_status === "partial"
                          ? t("sales.partial")
                          : t("sales.unpaid")}
                    </Badge>
                  </div>
                  <p className="mt-0.5 truncate text-xs text-ink-500">
                    {sale.items.length > 0
                      ? sale.items.map((item) => item.product_name).join(", ")
                      : t("sales.totalOnly")}
                  </p>
                  <p className="mt-0.5 text-[11px] text-ink-300">
                    {formatDate(sale.sale_date, lang)} · {formatTime(sale.created_at, lang)}
                    {sale.item_count > 0 ? ` · ${sale.item_count} ${t("sales.itemCount")}` : ""}
                  </p>
                </div>
                <div className="flex shrink-0 items-center">
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={t("sales.view")}
                    onClick={() => setViewing(sale)}
                  >
                    <Eye className="h-4 w-4" />
                  </Button>
                  {sale.status === "completed" ? (
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={t("sales.cancelSale")}
                      onClick={() => setCancelTarget(sale)}
                    >
                      <X className="h-4 w-4" />
                    </Button>
                  ) : (
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={t("sales.deleteSale")}
                      onClick={() => setDeleteTarget(sale)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>

      {formOpen ? (
        <NewSaleModal
          products={products.data?.items ?? []}
          productsLoading={products.loading}
          customers={customers.data?.items ?? []}
          customersLoading={customers.loading}
          onClose={() => setFormOpen(false)}
          onSaved={() => {
            setFormOpen(false);
            reload();
            products.reload();
          }}
        />
      ) : null}

      <Modal
        open={Boolean(viewing)}
        onClose={() => setViewing(null)}
        title={t("sales.saleDetails")}
        description={viewing ? formatDate(viewing.sale_date, lang) : undefined}
        size="md"
      >
        {viewing ? (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={viewing.status === "cancelled" ? "danger" : "brand"}>
                {viewing.status === "cancelled" ? t("sales.cancelled") : t("sales.completed")}
              </Badge>
              {viewing.source === "voice" ? (
                <Badge tone="info">{t("common.voiceBadge")}</Badge>
              ) : null}
              {viewing.is_demo ? <Badge tone="neutral">{t("common.demoBadge")}</Badge> : null}
            </div>
            {viewing.items.length > 0 ? (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-line text-left text-xs text-ink-500">
                    <th className="py-2 font-medium">{t("sales.products")}</th>
                    <th className="py-2 text-right font-medium">{t("sales.qty")}</th>
                    <th className="py-2 text-right font-medium">{t("sales.price")}</th>
                    <th className="py-2 text-right font-medium">{t("common.total")}</th>
                  </tr>
                </thead>
                <tbody>
                  {viewing.items.map((item) => (
                    <tr key={item.id} className="border-b border-line/60">
                      <td className="py-2 pr-2">{item.product_name}</td>
                      <td className="py-2 text-right tabular-nums">
                        {formatQty(item.quantity, item.unit)}
                      </td>
                      <td className="py-2 text-right tabular-nums">{formatMoney(item.unit_price)}</td>
                      <td className="py-2 text-right font-medium tabular-nums">
                        {formatMoney(item.line_total)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="rounded-lg bg-canvas px-3 py-2 text-sm text-ink-500">
                {t("sales.totalOnly")}
              </p>
            )}
            <div className="flex items-center justify-between border-t border-line pt-3">
              <span className="text-sm text-ink-500">{t("sales.saleTotal")}</span>
              <span className="text-lg font-semibold tabular-nums">{formatMoney(viewing.total_amount)}</span>
            </div>
            <div className="divide-y divide-line/60 rounded-xl bg-canvas/60 px-3">
              <DataRow label={t("sales.customer")} value={viewing.customer_name ?? t("sales.walkIn")} />
              <DataRow
                label={t("sales.paymentStatus")}
                value={
                  viewing.payment_status === "paid"
                    ? t("sales.paid")
                    : viewing.payment_status === "partial"
                      ? t("sales.partial")
                      : t("sales.unpaid")
                }
              />
              <DataRow label={t("sales.amountPaid")} value={formatMoney(viewing.amount_paid)} />
              <DataRow label={t("sales.creditSales")} value={formatMoney(viewing.credit_amount)} />
            </div>
            {viewing.payments.length > 0 ? (
              <div>
                <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                  {t("history.paymentBreakdown")}
                </p>
                <div className="divide-y divide-line/60">
                  {viewing.payments.map((payment) => (
                    <DataRow
                      key={payment.id}
                      label={payment.method}
                      value={formatMoney(payment.amount)}
                    />
                  ))}
                </div>
              </div>
            ) : null}
            {viewing.note ? (
              <p className="text-xs text-ink-500">
                {t("common.notes")}: {viewing.note}
              </p>
            ) : null}
            {viewing.status === "completed" ? (
              <Button
                variant="dangerSoft"
                className="w-full"
                onClick={() => {
                  setCancelTarget(viewing);
                  setViewing(null);
                }}
              >
                <X className="h-4 w-4" /> {t("sales.cancelSale")}
              </Button>
            ) : null}
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title={t("sales.cancelConfirmTitle")}
        body={t("sales.cancelConfirmBody")}
        confirmLabel={t("sales.cancelSale")}
        cancelLabel={t("common.cancel")}
        busy={actionBusy}
        onConfirm={() => void cancelSale()}
        onCancel={() => setCancelTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={t("sales.deleteSale")}
        body={t("sales.deleteSaleBody")}
        confirmLabel={t("common.delete")}
        cancelLabel={t("common.cancel")}
        busy={actionBusy}
        onConfirm={() => void deleteSale()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}

function NewSaleModal({
  products,
  productsLoading,
  customers,
  customersLoading,
  onClose,
  onSaved,
}: {
  products: Product[];
  productsLoading: boolean;
  customers: Customer[];
  customersLoading: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const { notify } = useToast();
  const [mode, setMode] = useState<Mode>("items");
  const [saleDate, setSaleDate] = useState(todayISO());
  const [lines, setLines] = useState<DraftLine[]>([newLine()]);
  const [totalAmount, setTotalAmount] = useState("");
  const [customerId, setCustomerId] = useState("");
  const [paymentMode, setPaymentMode] = useState<"paid" | "partial" | "unpaid">("paid");
  const [paymentMethod, setPaymentMethod] = useState("cash");
  const [amountPaid, setAmountPaid] = useState("");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const productById = useMemo(() => {
    const map = new Map<number, Product>();
    products.forEach((product) => map.set(product.id, product));
    return map;
  }, [products]);

  const lineTotal = (line: DraftLine) => {
    const quantity = Number(line.quantity) || 0;
    const price =
      Number(line.price) ||
      (line.productId ? (productById.get(Number(line.productId))?.selling_price ?? 0) : 0);
    return quantity * price;
  };

  const computedTotal = lines.reduce((sum, line) => sum + lineTotal(line), 0);
  const saleTotal = mode === "items" ? computedTotal : Number(totalAmount) || 0;
  const paidNow = Number(amountPaid) || 0;
  const remaining = Math.max(0, saleTotal - paidNow);

  const updateLine = (key: string, patch: Partial<DraftLine>) => {
    setLines((current) => current.map((line) => (line.key === key ? { ...line, ...patch } : line)));
    setFormError(null);
  };

  const selectProduct = (key: string, value: string) => {
    const product = productById.get(Number(value));
    updateLine(key, {
      productId: value,
      price: product ? String(product.selling_price) : "",
      quantity: "1",
    });
  };

  const submit = async () => {
    setFormError(null);
    const payload: Record<string, unknown> = {
      sale_date: saleDate,
      note: note.trim() || undefined,
    };

    if (mode === "items") {
      const items = lines
        .filter((line) => line.productId !== "" && Number(line.quantity) > 0)
        .map((line) => ({
          product_id: Number(line.productId),
          quantity: Number(line.quantity),
          unit_price: line.price.trim() === "" ? undefined : Number(line.price),
        }));

      if (items.length === 0) {
        setFormError(t("sales.noProducts"));
        return;
      }

      for (const item of items) {
        const product = productById.get(item.product_id);
        if (!product) {
          setFormError(t("common.errorGeneric"));
          return;
        }
        if (item.quantity > product.stock_qty) {
          setFormError(
            `${product.name}: ${t("inventory.stock")} ${formatQty(product.stock_qty, product.unit)}`,
          );
          return;
        }
      }
      payload.items = items;
    } else {
      const amount = Number(totalAmount);
      if (!amount || amount <= 0) {
        setFormError(t("common.errorGeneric"));
        return;
      }
      payload.total_amount = amount;
    }

    if (paymentMode !== "paid" && !customerId) {
      setFormError(t("sales.customerRequired"));
      return;
    }
    if (paymentMode === "partial" && (paidNow <= 0 || paidNow >= saleTotal)) {
      setFormError(t("sales.partialAmountRequired"));
      return;
    }

    if (customerId) payload.customer_id = Number(customerId);
    if (paymentMode === "unpaid") {
      payload.payment_status = "unpaid";
      payload.payment_method = "credit";
    } else if (paymentMode === "partial") {
      payload.amount_paid = paidNow;
      payload.payment_method = paymentMethod;
    } else if (saleTotal > 0) {
      payload.payment_method = paymentMethod;
      payload.payments = [{ method: paymentMethod, amount: saleTotal }];
    } else {
      payload.payment_status = "paid";
      payload.payment_method = paymentMethod;
    }

    setSaving(true);
    try {
      await api.post("/sales", payload);
      notify(t("sales.saleSaved"));
      onSaved();
    } catch (caught) {
      setFormError(caught instanceof Error ? caught.message : t("common.errorGeneric"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={t("sales.newSale")}
      size="lg"
      footer={
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <p className="text-[11px] uppercase tracking-wide text-ink-500">{t("sales.saleTotal")}</p>
            <p className="text-lg font-semibold tabular-nums">
              {formatMoney(mode === "items" ? computedTotal : Number(totalAmount) || 0)}
            </p>
          </div>
          <div className="flex gap-2">
            <Button variant="secondary" onClick={onClose} disabled={saving}>
              {t("common.cancel")}
            </Button>
            <Button onClick={() => void submit()} disabled={saving}>
              {saving ? t("common.saving") : t("sales.saveSale")}
            </Button>
          </div>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <Segmented
            options={[
              { value: "items", label: t("sales.products") },
              { value: "total", label: t("sales.totalOnly") },
            ]}
            value={mode}
            onChange={(value) => {
              setMode(value);
              setFormError(null);
            }}
          />
          <Field label={t("sales.saleDate")} className="sm:w-44">
            <Input
              type="date"
              value={saleDate}
              onChange={(event) => setSaleDate(event.target.value || todayISO())}
            />
          </Field>
        </div>

        <div className="space-y-3 rounded-xl border border-line bg-canvas/40 p-3">
          <Field label={t("sales.customer")}>
            <Select
              value={customerId}
              onChange={(event) => {
                setCustomerId(event.target.value);
                setFormError(null);
              }}
            >
              <option value="">{t("sales.walkIn")}</option>
              {customers.map((customer) => (
                <option key={customer.id} value={customer.id}>
                  {customer.name}
                  {customer.balance > 0 ? ` · ${formatMoney(customer.balance)}` : ""}
                </option>
              ))}
            </Select>
            {customersLoading && customers.length === 0 ? (
              <p className="mt-1 text-[11px] text-ink-500">{t("common.loading")}</p>
            ) : null}
          </Field>
          <div className="grid gap-2 sm:grid-cols-2">
            <Field label={t("sales.paymentStatus")}>
              <Select
                value={paymentMode}
                onChange={(event) => {
                  setPaymentMode(event.target.value as "paid" | "partial" | "unpaid");
                  setFormError(null);
                }}
              >
                <option value="paid">{t("sales.paid")}</option>
                <option value="partial">{t("sales.partial")}</option>
                <option value="unpaid">{t("sales.unpaid")}</option>
              </Select>
            </Field>
            {paymentMode !== "unpaid" ? (
              <Field label={t("sales.paymentMethod")}>
                <Select
                  value={paymentMethod}
                  onChange={(event) => setPaymentMethod(event.target.value)}
                >
                  <option value="cash">{t("sales.methodCash")}</option>
                  <option value="upi">{t("sales.methodUpi")}</option>
                  <option value="card">{t("sales.methodCard")}</option>
                  <option value="digital">{t("sales.methodDigital")}</option>
                  <option value="other">{t("sales.methodOther")}</option>
                </Select>
              </Field>
            ) : null}
          </div>
          {paymentMode === "partial" ? (
            <Field
              label={t("sales.amountPaid")}
              hint={`${t("sales.creditSales")}: ${formatMoney(remaining)}`}
            >
              <Input
                type="number"
                min="0.01"
                step="0.01"
                inputMode="decimal"
                value={amountPaid}
                onChange={(event) => {
                  setAmountPaid(event.target.value);
                  setFormError(null);
                }}
                placeholder="0"
              />
            </Field>
          ) : null}
          {paymentMode !== "paid" ? (
            <p className="text-[11px] leading-relaxed text-ink-500">
              {t("sales.customerRequired")}
            </p>
          ) : null}
        </div>

        {mode === "total" ? (
          <div className="space-y-3">
            <p className="rounded-xl bg-canvas px-3 py-2 text-xs leading-relaxed text-ink-500">
              {t("sales.totalOnlyHint")}
            </p>
            <Field label={t("sales.totalAmount")}>
              <Input
                type="number"
                min="1"
                step="0.01"
                inputMode="decimal"
                value={totalAmount}
                onChange={(event) => {
                  setTotalAmount(event.target.value);
                  setFormError(null);
                }}
                placeholder="2500"
              />
            </Field>
          </div>
        ) : productsLoading && products.length === 0 ? (
          <LoadingBlock />
        ) : products.length === 0 ? (
          <div className="rounded-xl bg-canvas p-4 text-center text-sm text-ink-500">
            <p>{t("sales.noProducts")}</p>
            <Link to="/inventory?new=1" className="mt-2 inline-flex text-sm font-semibold text-brand-700">
              {t("inventory.addProduct")}
            </Link>
          </div>
        ) : (
          <div className="space-y-2.5">
            {lines.map((line, index) => {
              const product = line.productId ? productById.get(Number(line.productId)) : undefined;
              return (
                <div key={line.key} className="rounded-xl border border-line p-3">
                  <div className="flex items-start gap-2">
                    <div className="min-w-0 flex-1">
                      <Select
                        value={line.productId}
                        onChange={(event) => selectProduct(line.key, event.target.value)}
                        aria-label={t("sales.selectProduct")}
                      >
                        <option value="">{t("sales.selectProduct")}</option>
                        {products.map((option) => (
                          <option key={option.id} value={option.id}>
                            {option.name} · {formatMoney(option.selling_price)}/{option.unit}
                          </option>
                        ))}
                      </Select>
                    </div>
                    {lines.length > 1 ? (
                      <button
                        type="button"
                        onClick={() => setLines((current) => current.filter((item) => item.key !== line.key))}
                        aria-label={t("sales.removeLine")}
                        className="flex h-11 w-9 items-center justify-center rounded-lg text-ink-500 hover:bg-canvas"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    ) : null}
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-2">
                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-ink-500">
                        {t("sales.qty")}
                      </label>
                      <Input
                        type="number"
                        min="0.001"
                        step="0.001"
                        inputMode="decimal"
                        value={line.quantity}
                        onChange={(event) => updateLine(line.key, { quantity: event.target.value })}
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-ink-500">
                        {t("sales.price")}
                      </label>
                      <Input
                        type="number"
                        min="0"
                        step="0.01"
                        inputMode="decimal"
                        value={line.price}
                        onChange={(event) => updateLine(line.key, { price: event.target.value })}
                        placeholder={product ? String(product.selling_price) : "0"}
                      />
                    </div>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-[11px] text-ink-500">
                    <span>
                      {product
                        ? `${t("inventory.stock")}: ${formatQty(product.stock_qty, product.unit)}`
                        : `#${index + 1}`}
                    </span>
                    <span className="font-semibold text-ink-700">{formatMoney(lineTotal(line))}</span>
                  </div>
                </div>
              );
            })}
            <Button
              variant="soft"
              size="sm"
              className="w-full"
              onClick={() => setLines((current) => [...current, newLine()])}
            >
              <Plus className="h-4 w-4" /> {t("sales.addLine")}
            </Button>
          </div>
        )}

        <Field label={t("sales.noteOptional")}>
          <Textarea
            rows={2}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder={t("common.notes")}
          />
        </Field>

        {formError ? (
          <p className="rounded-lg bg-danger-50 px-3 py-2 text-sm text-danger-600">{formError}</p>
        ) : null}
      </div>
    </Modal>
  );
}
