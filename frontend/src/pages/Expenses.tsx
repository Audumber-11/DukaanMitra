import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Plus, ReceiptText, Trash2, Wallet } from "lucide-react";
import { api } from "../lib/api";
import { formatDate, formatMoney, monthISO, todayISO } from "../lib/format";
import { useApi } from "../lib/useApi";
import { useI18n } from "../lib/i18n";
import type { Expense, ExpenseListResponse } from "../lib/types";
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
  SectionCard,
  Select,
  StatCard,
  Textarea,
  cn,
  useToast,
} from "../components/ui";

const CATEGORIES = ["Electricity", "Rent", "Transport", "Packaging", "Other"] as const;
const CATEGORY_KEYS: Record<string, string> = {
  Electricity: "expenses.electricity",
  Rent: "expenses.rent",
  Transport: "expenses.transport",
  Packaging: "expenses.packaging",
  Other: "expenses.other",
};

function monthRange(month: string): { start: string; end: string } {
  const [year, monthNumber] = month.split("-").map(Number);
  const lastDay = new Date(year, monthNumber, 0).getDate();
  return {
    start: `${month}-01`,
    end: `${month}-${String(lastDay).padStart(2, "0")}`,
  };
}

export default function ExpensesPage() {
  const { t, lang } = useI18n();
  const { notify } = useToast();
  const [params, setParams] = useSearchParams();
  const [month, setMonth] = useState(monthISO());
  const [category, setCategory] = useState("");
  const [formOpen, setFormOpen] = useState(params.get("new") === "1");
  const [deleteTarget, setDeleteTarget] = useState<Expense | null>(null);
  const [deleting, setDeleting] = useState(false);

  const range = monthRange(month);
  const { data, loading, error, networkError, reload } = useApi<ExpenseListResponse>(
    () =>
      api.get<ExpenseListResponse>(
        `/expenses?from_date=${range.start}&to_date=${range.end}${
          category ? `&category=${encodeURIComponent(category)}` : ""
        }`,
      ),
    [month, category],
  );

  const categoryTotals = new Map<string, number>();
  (data?.items ?? []).forEach((expense) => {
    categoryTotals.set(
      expense.category,
      (categoryTotals.get(expense.category) ?? 0) + expense.amount,
    );
  });
  const totalForBars = data?.total ?? 0;

  const removeExpense = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.del(`/expenses/${deleteTarget.id}`);
      notify(t("common.delete"));
      setDeleteTarget(null);
      reload();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setDeleting(false);
    }
  };

  const openForm = () => {
    setFormOpen(true);
    if (params.get("new")) {
      const next = new URLSearchParams(params);
      next.delete("new");
      setParams(next, { replace: true });
    }
  };

  return (
    <div>
      <PageHeader
        title={t("expenses.title")}
        subtitle={t("expenses.subtitle")}
        actions={
          <Button onClick={openForm}>
            <Plus className="h-4 w-4" /> {t("expenses.addExpense")}
          </Button>
        }
      />

      <div className="mb-4 grid grid-cols-2 gap-3">
        <StatCard
          label={t("expenses.monthTotal")}
          value={formatMoney(data?.total ?? 0)}
          icon={<Wallet className="h-4 w-4" />}
          tone="saffron"
        />
        <StatCard
          label={t("common.entries")}
          value={String(data?.count ?? 0)}
          tone="info"
          icon={<ReceiptText className="h-4 w-4" />}
        />
      </div>

      <div className="mb-3 flex flex-col gap-2 sm:flex-row">
        <input
          type="month"
          value={month}
          onChange={(event) => setMonth(event.target.value || monthISO())}
          aria-label={t("common.month")}
          className="h-11 rounded-xl border border-line bg-white px-3 text-sm font-medium text-ink-900 focus:border-brand-500 focus:outline-none"
        />
        <Select
          value={category}
          onChange={(event) => setCategory(event.target.value)}
          aria-label={t("expenses.filterCategory")}
          className="sm:max-w-xs"
        >
          <option value="">{t("inventory.allCategories")}</option>
          {CATEGORIES.map((option) => (
            <option key={option} value={option}>
              {t(CATEGORY_KEYS[option])}
            </option>
          ))}
        </Select>
      </div>

      {networkError || error ? (
        <ErrorBanner message={error ?? ""} networkError={networkError} onRetry={reload} className="mb-4" />
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[0.85fr_1.15fr]">
        <SectionCard title={t("expenses.byCategory")}>
          {categoryTotals.size === 0 ? (
            <p className="py-4 text-center text-sm text-ink-500">{t("common.none")}</p>
          ) : (
            <ul className="space-y-3">
              {Array.from(categoryTotals.entries())
                .sort((a, b) => b[1] - a[1])
                .map(([name, total]) => {
                  const percent = totalForBars > 0 ? Math.round((total / totalForBars) * 100) : 0;
                  return (
                    <li key={name}>
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-ink-700">{t(CATEGORY_KEYS[name] ?? "expenses.other")}</span>
                        <span className="tabular-nums text-ink-500">{formatMoney(total)}</span>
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

        <SectionCard title={t("common.entries")} contentClassName="p-0">
          {loading && !data ? (
            <LoadingBlock />
          ) : (data?.items.length ?? 0) === 0 ? (
            <EmptyState
              icon={<Wallet className="h-6 w-6" />}
              title={t("expenses.noExpenses")}
              action={
                <Button onClick={openForm}>
                  <Plus className="h-4 w-4" /> {t("expenses.addExpense")}
                </Button>
              }
            />
          ) : (
            <ul className="divide-y divide-line">
              {data?.items.map((expense) => (
                <li key={expense.id} className="flex items-center gap-2 px-4 py-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <p className="text-sm font-semibold tabular-nums text-ink-900">
                        {formatMoney(expense.amount)}
                      </p>
                      <Badge tone="saffron">
                        {t(CATEGORY_KEYS[expense.category] ?? "expenses.other")}
                      </Badge>
                      {expense.source === "voice" ? (
                        <Badge tone="info">{t("common.voiceBadge")}</Badge>
                      ) : expense.is_demo ? (
                        <Badge tone="neutral">{t("common.demoBadge")}</Badge>
                      ) : null}
                    </div>
                    <p className="mt-0.5 truncate text-xs text-ink-500">
                      {formatDate(expense.expense_date, lang)}
                      {expense.description ? ` · ${expense.description}` : ""}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(expense)}
                    aria-label={t("common.delete")}
                    className={cn(
                      "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg",
                      "text-ink-300 hover:bg-danger-50 hover:text-danger-500",
                    )}
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </SectionCard>
      </div>

      {formOpen ? (
        <ExpenseModal
          defaultDate={
            month === monthISO() ? todayISO() : `${month}-01`
          }
          onClose={() => setFormOpen(false)}
          onSaved={() => {
            setFormOpen(false);
            reload();
          }}
        />
      ) : null}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={t("common.delete")}
        body={t("expenses.deleteExpenseBody")}
        confirmLabel={t("common.delete")}
        cancelLabel={t("common.cancel")}
        busy={deleting}
        onConfirm={() => void removeExpense()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}

function ExpenseModal({
  defaultDate,
  onClose,
  onSaved,
}: {
  defaultDate: string;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const { notify } = useToast();
  const [category, setCategory] = useState<string>("Other");
  const [amount, setAmount] = useState("");
  const [expenseDate, setExpenseDate] = useState(defaultDate || todayISO());
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const submit = async () => {
    const value = Number(amount);
    if (!value || value <= 0) {
      setFormError(t("common.errorGeneric"));
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      await api.post("/expenses", {
        category,
        amount: value,
        expense_date: expenseDate,
        description: description.trim() || undefined,
      });
      notify(t("expenses.expenseSaved"));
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
      title={t("expenses.addExpense")}
      footer={
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            {t("common.cancel")}
          </Button>
          <Button onClick={() => void submit()} disabled={saving || !amount}>
            {saving ? t("common.saving") : t("common.save")}
          </Button>
        </div>
      }
    >
      <div className="space-y-3">
        <div className="grid gap-2 sm:grid-cols-2">
          <Field label={t("common.category")}>
            <Select value={category} onChange={(event) => setCategory(event.target.value)}>
              {CATEGORIES.map((option) => (
                <option key={option} value={option}>
                  {t(CATEGORY_KEYS[option])}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t("common.amount")} required>
            <Input
              type="number"
              min="1"
              step="0.01"
              inputMode="decimal"
              value={amount}
              onChange={(event) => {
                setAmount(event.target.value);
                setFormError(null);
              }}
              placeholder="200"
              autoFocus
            />
          </Field>
        </div>
        <Field label={t("common.date")}>
          <Input
            type="date"
            value={expenseDate}
            onChange={(event) => setExpenseDate(event.target.value || todayISO())}
          />
        </Field>
        <Field label={t("common.description")}>
          <Textarea
            rows={2}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder={t("common.optional")}
          />
        </Field>
        {formError ? (
          <p className="rounded-lg bg-danger-50 px-3 py-2 text-sm text-danger-600">{formError}</p>
        ) : null}
      </div>
    </Modal>
  );
}
