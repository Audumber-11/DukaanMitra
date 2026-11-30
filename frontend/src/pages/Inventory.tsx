import { useDeferredValue, useEffect, useState } from "react";
import { Boxes, Package, Pencil, Plus, Trash2, TriangleAlert } from "lucide-react";
import { api } from "../lib/api";
import { formatDate, formatMoney, formatQty } from "../lib/format";
import { useApi } from "../lib/useApi";
import { useI18n } from "../lib/i18n";
import type { Product, ProductListResponse } from "../lib/types";
import {
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  Field,
  Input,
  LoadingBlock,
  Modal,
  PageHeader,
  SearchInput,
  SectionCard,
  Segmented,
  Select,
  StatCard,
  Switch,
  cn,
  useToast,
} from "../components/ui";

interface StockMovement {
  id: number;
  kind: string;
  quantity_delta: number;
  unit_cost: number | null;
  total_cost: number | null;
  source: string;
  note: string | null;
  sale_id: number | null;
  created_at: string;
}

const UNIT_OPTIONS = [
  "kg",
  "g",
  "litre",
  "ml",
  "packet",
  "bottle",
  "box",
  "dozen",
  "pcs",
  "bag",
];
const MOVEMENT_KEYS: Record<string, string> = {
  purchase: "inventory.purchase",
  adjustment: "inventory.adjustment",
  sale: "nav.sales",
  sale_cancel: "sales.cancelled",
  demo: "common.demoBadge",
};

export default function InventoryPage() {
  const { t } = useI18n();
  const { notify } = useToast();
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);
  const [lowOnly, setLowOnly] = useState(false);
  const [category, setCategory] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Product | null>(null);
  const [stockTarget, setStockTarget] = useState<Product | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Product | null>(null);
  const [deleting, setDeleting] = useState(false);

  const { data, loading, error, networkError, reload } = useApi<ProductListResponse>(
    () =>
      api.get<ProductListResponse>(
        `/products?search=${encodeURIComponent(deferredSearch)}${lowOnly ? "&low_stock=true" : ""}${
          category ? `&category=${encodeURIComponent(category)}` : ""
        }`,
      ),
    [deferredSearch, lowOnly, category],
  );

  const removeProduct = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.del(`/products/${deleteTarget.id}`);
      notify(t("common.delete"));
      setDeleteTarget(null);
      reload();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div>
      <PageHeader
        title={t("inventory.title")}
        subtitle={t("inventory.subtitle")}
        actions={
          <Button
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
          >
            <Plus className="h-4 w-4" /> {t("inventory.addProduct")}
          </Button>
        }
      />

      <div className="mb-4 grid grid-cols-3 gap-2.5 sm:gap-3">
        <StatCard
          label={t("inventory.totalItems")}
          value={String(data?.count ?? 0)}
          icon={<Package className="h-4 w-4" />}
        />
        <StatCard
          label={t("inventory.stockValue")}
          value={formatMoney(data?.total_inventory_value ?? 0)}
          tone="info"
          icon={<Boxes className="h-4 w-4" />}
        />
        <StatCard
          label={t("dashboard.lowStock")}
          value={String(data?.low_stock_count ?? 0)}
          tone="saffron"
          icon={<TriangleAlert className="h-4 w-4" />}
        />
      </div>

      <div className="mb-3 space-y-2.5">
        <div className="flex flex-col gap-2 sm:flex-row">
          <SearchInput
            value={search}
            onChange={setSearch}
            placeholder={t("inventory.searchPlaceholder")}
            className="flex-1"
          />
          <Select
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            className="sm:w-52"
            aria-label={t("common.category")}
          >
            <option value="">{t("inventory.allCategories")}</option>
            {(data?.categories ?? []).map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </Select>
        </div>
        <Switch checked={lowOnly} onChange={setLowOnly} label={t("inventory.lowOnly")} />
      </div>

      {networkError || error ? (
        <ErrorBanner message={error ?? ""} networkError={networkError} onRetry={reload} className="mb-4" />
      ) : null}

      {loading && !data ? <LoadingBlock /> : null}

      {data && data.items.length === 0 ? (
        <SectionCard>
          <EmptyState
            icon={<Package className="h-6 w-6" />}
            title={t("inventory.noProducts")}
            action={
              <Button
                onClick={() => {
                  setEditing(null);
                  setFormOpen(true);
                }}
              >
                <Plus className="h-4 w-4" /> {t("inventory.addProduct")}
              </Button>
            }
          />
        </SectionCard>
      ) : null}

      {data && data.items.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {data.items.map((product) => (
            <div
              key={product.id}
              className={cn(
                "rounded-2xl border bg-white p-4",
                product.is_low_stock ? "border-saffron-200" : "border-line",
              )}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate text-[15px] font-semibold text-ink-900">{product.name}</p>
                  <p className="truncate text-xs text-ink-500">{product.category}</p>
                </div>
                {product.is_low_stock ? (
                  <Badge tone="saffron">
                    <TriangleAlert className="h-3 w-3" />
                    {formatQty(product.stock_qty, product.unit)}
                  </Badge>
                ) : (
                  <Badge tone="brand">{formatQty(product.stock_qty, product.unit)}</Badge>
                )}
              </div>

              <div className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs">
                <div>
                  <p className="text-ink-500">{t("inventory.purchasePrice")}</p>
                  <p className="font-semibold tabular-nums">{formatMoney(product.purchase_price)}</p>
                </div>
                <div>
                  <p className="text-ink-500">{t("inventory.sellingPrice")}</p>
                  <p className="font-semibold tabular-nums">{formatMoney(product.selling_price)}</p>
                </div>
                <div>
                  <p className="text-ink-500">{t("inventory.margin")}</p>
                  <p className="font-semibold tabular-nums">{formatMoney(product.margin)}</p>
                </div>
                <div>
                  <p className="text-ink-500">{t("inventory.stockValue")}</p>
                  <p className="font-semibold tabular-nums">{formatMoney(product.stock_value)}</p>
                </div>
              </div>

              <div className="mt-3 flex items-center gap-1.5">
                <Button variant="soft" size="sm" onClick={() => setStockTarget(product)}>
                  <Plus className="h-3.5 w-3.5" /> {t("inventory.stock")}
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setEditing(product);
                    setFormOpen(true);
                  }}
                >
                  <Pencil className="h-3.5 w-3.5" /> {t("common.edit")}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  className="ml-auto text-ink-300 hover:text-danger-500"
                  aria-label={t("inventory.deleteProduct")}
                  onClick={() => setDeleteTarget(product)}
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {formOpen ? (
        <ProductFormModal
          product={editing}
          categories={data?.categories ?? []}
          onClose={() => setFormOpen(false)}
          onSaved={() => {
            setFormOpen(false);
            reload();
          }}
        />
      ) : null}

      {stockTarget ? (
        <StockModal
          product={stockTarget}
          onClose={() => setStockTarget(null)}
          onSaved={() => {
            setStockTarget(null);
            reload();
          }}
        />
      ) : null}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={t("inventory.deleteProduct")}
        body={t("inventory.deleteProductBody")}
        confirmLabel={t("common.delete")}
        cancelLabel={t("common.cancel")}
        busy={deleting}
        onConfirm={() => void removeProduct()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}

function ProductFormModal({
  product,
  categories,
  onClose,
  onSaved,
}: {
  product: Product | null;
  categories: string[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const { notify } = useToast();
  const [name, setName] = useState(product?.name ?? "");
  const [category, setCategory] = useState(product?.category ?? "");
  const [purchasePrice, setPurchasePrice] = useState(
    product ? String(product.purchase_price) : "",
  );
  const [sellingPrice, setSellingPrice] = useState(
    product ? String(product.selling_price) : "",
  );
  const [stock, setStock] = useState(product ? String(product.stock_qty) : "0");
  const [unit, setUnit] = useState(product?.unit ?? "kg");
  const [threshold, setThreshold] = useState(
    product ? String(product.low_stock_threshold) : "5",
  );
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const submit = async () => {
    if (!name.trim()) {
      setFormError(t("common.errorGeneric"));
      return;
    }
    if (Number(sellingPrice) < 0 || Number(purchasePrice) < 0) {
      setFormError(t("common.errorGeneric"));
      return;
    }
    setSaving(true);
    setFormError(null);
    const payload: Record<string, unknown> = {
      name: name.trim(),
      category: category.trim() || "General",
      purchase_price: Number(purchasePrice) || 0,
      selling_price: Number(sellingPrice) || 0,
      unit: unit.trim() || "pcs",
      low_stock_threshold: Number(threshold) || 0,
    };
    try {
      if (product) {
        await api.patch(`/products/${product.id}`, payload);
      } else {
        await api.post("/products", { ...payload, stock_qty: Number(stock) || 0 });
      }
      notify(t("inventory.productSaved"));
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
      title={product ? t("inventory.editProduct") : t("inventory.addProduct")}
      size="md"
      footer={
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            {t("common.cancel")}
          </Button>
          <Button onClick={() => void submit()} disabled={saving}>
            {saving ? t("common.saving") : t("common.save")}
          </Button>
        </div>
      }
    >
      <div className="space-y-3">
        <Field label={t("inventory.productName")} required>
          <Input
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              setFormError(null);
            }}
            placeholder="Sugar"
            autoFocus
          />
        </Field>
        <div className="grid gap-2 sm:grid-cols-2">
          <Field label={t("common.category")}>
            <Input
              value={category}
              onChange={(event) => setCategory(event.target.value)}
              list="category-options"
              placeholder={t("inventory.categoryPlaceholder")}
            />
            <datalist id="category-options">
              {categories.map((option) => (
                <option key={option} value={option} />
              ))}
            </datalist>
          </Field>
          <Field label={t("inventory.unit")}>
            <Input
              value={unit}
              onChange={(event) => setUnit(event.target.value)}
              list="unit-options"
              placeholder={t("inventory.unitPlaceholder")}
            />
            <datalist id="unit-options">
              {UNIT_OPTIONS.map((option) => (
                <option key={option} value={option} />
              ))}
            </datalist>
          </Field>
          <Field label={t("inventory.purchasePrice")}>
            <Input
              type="number"
              min="0"
              step="0.01"
              inputMode="decimal"
              value={purchasePrice}
              onChange={(event) => setPurchasePrice(event.target.value)}
              placeholder="42"
            />
          </Field>
          <Field label={t("inventory.sellingPrice")}>
            <Input
              type="number"
              min="0"
              step="0.01"
              inputMode="decimal"
              value={sellingPrice}
              onChange={(event) => setSellingPrice(event.target.value)}
              placeholder="52"
            />
          </Field>
          {!product ? (
            <Field label={t("inventory.openingStock")}>
              <Input
                type="number"
                min="0"
                step="0.001"
                inputMode="decimal"
                value={stock}
                onChange={(event) => setStock(event.target.value)}
              />
            </Field>
          ) : null}
          <Field label={t("inventory.lowStockThreshold")} hint={t("inventory.stockHint")}>
            <Input
              type="number"
              min="0"
              step="1"
              inputMode="numeric"
              value={threshold}
              onChange={(event) => setThreshold(event.target.value)}
            />
          </Field>
        </div>
        {product ? (
          <p className="rounded-lg bg-canvas px-3 py-2 text-xs text-ink-500">
            {t("inventory.stock")}: {formatQty(product.stock_qty, product.unit)} ·{" "}
            {t("inventory.adjustStock")}
          </p>
        ) : null}
        {formError ? (
          <p className="rounded-lg bg-danger-50 px-3 py-2 text-sm text-danger-600">{formError}</p>
        ) : null}
      </div>
    </Modal>
  );
}

function StockModal({
  product,
  onClose,
  onSaved,
}: {
  product: Product;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const { notify } = useToast();
  const [direction, setDirection] = useState<"add" | "reduce">("add");
  const [quantity, setQuantity] = useState("");
  const [kind, setKind] = useState<"purchase" | "adjustment">("purchase");
  const [purchasePrice, setPurchasePrice] = useState("");
  const [sellingPrice, setSellingPrice] = useState("");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const movements = useApi<{ items: StockMovement[] }>(
    () => api.get<{ items: StockMovement[] }>(`/products/${product.id}/movements`),
    [product.id],
  );

  useEffect(() => {
    setDirection("add");
  }, [product.id]);

  const submit = async () => {
    const value = Number(quantity);
    if (!value || value <= 0) {
      setFormError(t("common.errorGeneric"));
      return;
    }
    const delta = direction === "add" ? value : -value;
    setSaving(true);
    setFormError(null);
    const payload: Record<string, unknown> = {
      quantity_delta: delta,
      kind: direction === "add" ? kind : "adjustment",
      note: note.trim() || undefined,
    };
    if (direction === "add" && kind === "purchase") {
      if (purchasePrice.trim() !== "") payload.purchase_price = Number(purchasePrice);
      if (sellingPrice.trim() !== "") payload.selling_price = Number(sellingPrice);
    }
    try {
      await api.post(`/products/${product.id}/stock`, payload);
      notify(t("inventory.stockUpdated"));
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
      title={t("inventory.adjustStock")}
      description={`${product.name} · ${formatQty(product.stock_qty, product.unit)}`}
      size="md"
      footer={
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            {t("common.cancel")}
          </Button>
          <Button onClick={() => void submit()} disabled={saving || !quantity}>
            {saving ? t("common.saving") : t("common.save")}
          </Button>
        </div>
      }
    >
      <div className="space-y-3">
        <Segmented
          options={[
            { value: "add", label: t("inventory.addStock") },
            { value: "reduce", label: t("inventory.reduceStock") },
          ]}
          value={direction}
          onChange={setDirection}
        />
        <Field label={`${t("common.quantity")} (${product.unit})`}>
          <Input
            type="number"
            min="0.001"
            step="0.001"
            inputMode="decimal"
            value={quantity}
            onChange={(event) => {
              setQuantity(event.target.value);
              setFormError(null);
            }}
            placeholder="5"
            autoFocus
          />
        </Field>
        {direction === "add" ? (
          <Field label={t("inventory.movementKind")}>
            <Select
              value={kind}
              onChange={(event) => setKind(event.target.value as "purchase" | "adjustment")}
            >
              <option value="purchase">{t("inventory.purchase")}</option>
              <option value="adjustment">{t("inventory.adjustment")}</option>
            </Select>
          </Field>
        ) : null}
        {direction === "add" && kind === "purchase" ? (
          <div className="rounded-xl border border-line bg-canvas/40 p-3">
            <p className="mb-2 text-xs font-semibold text-ink-700">{t("inventory.updatePrices")}</p>
            <div className="grid grid-cols-2 gap-2">
              <Field label={t("inventory.newPurchasePrice")}>
                <Input
                  type="number"
                  min="0"
                  step="0.01"
                  inputMode="decimal"
                  value={purchasePrice}
                  onChange={(event) => setPurchasePrice(event.target.value)}
                  placeholder={String(product.purchase_price)}
                />
              </Field>
              <Field label={t("inventory.newSellingPrice")}>
                <Input
                  type="number"
                  min="0"
                  step="0.01"
                  inputMode="decimal"
                  value={sellingPrice}
                  onChange={(event) => setSellingPrice(event.target.value)}
                  placeholder={String(product.selling_price)}
                />
              </Field>
            </div>
            <p className="mt-1.5 text-[11px] text-ink-500">{t("inventory.priceOptional")}</p>
            {Number(quantity) > 0 ? (
              <p className="mt-1 text-[11px] font-medium text-ink-700">
                {t("inventory.totalCost")}:{" "}
                {formatMoney(
                  Number(quantity) *
                    (purchasePrice.trim() === "" ? product.purchase_price : Number(purchasePrice) || 0),
                )}
              </p>
            ) : null}
          </div>
        ) : null}
        <Field label={t("common.notes")}>
          <Input
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder={t("common.optional")}
          />
        </Field>
        {formError ? (
          <p className="rounded-lg bg-danger-50 px-3 py-2 text-sm text-danger-600">{formError}</p>
        ) : null}

        <div>
          <p className="mb-2 text-sm font-semibold text-ink-900">{t("inventory.movements")}</p>
          {movements.loading && !movements.data ? (
            <LoadingBlock />
          ) : (movements.data?.items.length ?? 0) === 0 ? (
            <p className="rounded-lg bg-canvas px-3 py-3 text-center text-xs text-ink-500">
              {t("common.none")}
            </p>
          ) : (
            <ul className="max-h-52 divide-y divide-line overflow-y-auto rounded-xl border border-line">
              {movements.data?.items.slice(0, 12).map((movement) => (
                <li key={movement.id} className="flex items-center justify-between gap-2 px-3 py-2">
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-ink-900">
                      {t(MOVEMENT_KEYS[movement.kind] ?? "inventory.adjustment")}
                    </p>
                    <p className="truncate text-[10px] text-ink-500">
                      {formatDate(movement.created_at.slice(0, 10))}
                      {movement.total_cost !== null ? ` · ${formatMoney(movement.total_cost)}` : ""}
                      {movement.note ? ` · ${movement.note}` : ""}
                    </p>
                  </div>
                  <span
                    className={cn(
                      "shrink-0 text-xs font-semibold tabular-nums",
                      movement.quantity_delta >= 0 ? "text-brand-700" : "text-saffron-700",
                    )}
                  >
                    {movement.quantity_delta > 0 ? "+" : ""}
                    {formatQty(movement.quantity_delta)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </Modal>
  );
}
