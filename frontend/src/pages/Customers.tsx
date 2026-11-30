import { useState } from "react";
import { ArrowDownLeft, ArrowUpRight, Phone, Plus, Trash2, Users } from "lucide-react";
import { api } from "../lib/api";
import { formatDate, formatMoney, todayISO } from "../lib/format";
import { useApi } from "../lib/useApi";
import { useI18n } from "../lib/i18n";
import type { CustomerDetail, CustomerListResponse } from "../lib/types";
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
  Select,
  StatCard,
  Switch,
  cn,
  useToast,
} from "../components/ui";

export default function CustomersPage() {
  const { t } = useI18n();
  const [search, setSearch] = useState("");
  const [pendingOnly, setPendingOnly] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const { data, loading, error, networkError, reload } = useApi<CustomerListResponse>(
    () =>
      api.get<CustomerListResponse>(
        `/customers?search=${encodeURIComponent(search)}&only_with_dues=${pendingOnly}`,
      ),
    [search, pendingOnly],
  );

  return (
    <div>
      <PageHeader
        title={t("customers.title")}
        subtitle={t("customers.subtitle")}
        actions={
          <Button onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" /> {t("customers.addCustomer")}
          </Button>
        }
      />

      <div className="mb-4 grid grid-cols-2 gap-3">
        <StatCard
          label={t("customers.outstandingTotal")}
          value={formatMoney(data?.total_outstanding ?? 0)}
          tone="saffron"
        />
        <StatCard
          label={t("customers.customersWithDues")}
          value={String(data?.customers_with_dues ?? 0)}
          tone="info"
        />
      </div>

      <div className="mb-3 space-y-3">
        <SearchInput value={search} onChange={setSearch} placeholder={t("customers.searchPlaceholder")} />
        <Switch checked={pendingOnly} onChange={setPendingOnly} label={t("customers.pendingOnly")} />
      </div>

      {networkError || error ? (
        <ErrorBanner message={error ?? ""} networkError={networkError} onRetry={reload} className="mb-4" />
      ) : null}

      <SectionCard contentClassName="p-0">
        {loading && !data ? (
          <LoadingBlock />
        ) : (data?.items.length ?? 0) === 0 ? (
          <EmptyState
            icon={<Users className="h-6 w-6" />}
            title={t("customers.noCustomers")}
            action={
              <Button onClick={() => setAddOpen(true)}>
                <Plus className="h-4 w-4" /> {t("customers.addCustomer")}
              </Button>
            }
          />
        ) : (
          <ul className="divide-y divide-line">
            {data?.items.map((customer) => (
              <li key={customer.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(customer.id)}
                  className="flex w-full items-center gap-3 px-4 py-3 text-left transition-colors hover:bg-canvas/60"
                >
                  <span
                    className={cn(
                      "flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-sm font-semibold",
                      customer.has_due
                        ? "bg-saffron-50 text-saffron-700"
                        : "bg-brand-50 text-brand-700",
                    )}
                  >
                    {customer.name.slice(0, 2).toUpperCase()}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <p className="truncate text-sm font-semibold text-ink-900">{customer.name}</p>
                      {customer.is_demo ? <Badge tone="neutral">{t("common.demoBadge")}</Badge> : null}
                    </div>
                    <p className="mt-0.5 flex items-center gap-1 text-xs text-ink-500">
                      {customer.phone ? (
                        <>
                          <Phone className="h-3 w-3" /> {customer.phone}
                        </>
                      ) : (
                        t("customers.ledger")
                      )}
                    </p>
                  </div>
                  <div className="text-right">
                    <p
                      className={cn(
                        "text-sm font-semibold tabular-nums",
                        customer.has_due ? "text-saffron-700" : "text-ink-500",
                      )}
                    >
                      {formatMoney(customer.balance)}
                    </p>
                    <p className="text-[10px] text-ink-500">{t("customers.balance")}</p>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>

      <AddCustomerModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={() => {
          setAddOpen(false);
          reload();
        }}
      />

      {selectedId !== null ? (
        <CustomerDetailModal
          customerId={selectedId}
          onClose={() => setSelectedId(null)}
          onChanged={reload}
        />
      ) : null}
    </div>
  );
}

function AddCustomerModal({
  open,
  onClose,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const { notify } = useToast();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const submit = async () => {
    if (!name.trim()) {
      setFormError(t("common.errorGeneric"));
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      await api.post("/customers", { name: name.trim(), phone: phone.trim() || undefined });
      notify(t("customers.customerSaved"));
      setName("");
      setPhone("");
      onSaved();
    } catch (caught) {
      setFormError(caught instanceof Error ? caught.message : t("common.errorGeneric"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("customers.addCustomer")}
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
        <Field label={t("common.name")} required>
          <Input
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              setFormError(null);
            }}
            placeholder="Ramesh"
            autoFocus
          />
        </Field>
        <Field label={t("customers.phoneOptional")}>
          <Input
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            inputMode="tel"
            placeholder="90000 00000"
          />
        </Field>
        {formError ? (
          <p className="rounded-lg bg-danger-50 px-3 py-2 text-sm text-danger-600">{formError}</p>
        ) : null}
      </div>
    </Modal>
  );
}

function CustomerDetailModal({
  customerId,
  onClose,
  onChanged,
}: {
  customerId: number;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { t, lang } = useI18n();
  const { notify } = useToast();
  const [version, setVersion] = useState(0);
  const [entryKind, setEntryKind] = useState<"credit" | "repayment">("credit");
  const [amount, setAmount] = useState("");
  const [entryDate, setEntryDate] = useState(todayISO());
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [deleteEntryId, setDeleteEntryId] = useState<number | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const { data, loading, error, networkError, reload } = useApi<CustomerDetail>(
    () => api.get<CustomerDetail>(`/customers/${customerId}`),
    [customerId, version],
  );

  const saveEntry = async () => {
    const value = Number(amount);
    if (!value || value <= 0) {
      setFormError(t("common.errorGeneric"));
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      await api.post(`/customers/${customerId}/entries`, {
        kind: entryKind,
        amount: value,
        occurred_on: entryDate,
        note: note.trim() || undefined,
      });
      notify(t("customers.entrySaved"));
      setAmount("");
      setNote("");
      setVersion((current) => current + 1);
      onChanged();
    } catch (caught) {
      setFormError(caught instanceof Error ? caught.message : t("common.errorGeneric"));
    } finally {
      setSaving(false);
    }
  };

  const deleteEntry = async () => {
    if (deleteEntryId === null) return;
    setBusy(true);
    try {
      await api.del(`/customers/${customerId}/entries/${deleteEntryId}`);
      notify(t("common.delete"));
      setDeleteOpen(false);
      setDeleteEntryId(null);
      setVersion((current) => current + 1);
      onChanged();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setBusy(false);
    }
  };

  const removeCustomer = async () => {
    setBusy(true);
    try {
      await api.del(`/customers/${customerId}`);
      notify(t("common.delete"));
      setDeleteOpen(false);
      onChanged();
      onClose();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Modal
        open
        onClose={onClose}
        title={data?.name ?? t("customers.detailTitle")}
        description={data?.phone ?? undefined}
        size="lg"
      >
        {loading && !data ? (
          <LoadingBlock />
        ) : error || networkError ? (
          <ErrorBanner message={error ?? ""} networkError={networkError} onRetry={reload} />
        ) : data ? (
          <div className="space-y-4">
            <div className="rounded-2xl bg-brand-900 px-4 py-4 text-white">
              <p className="text-[11px] uppercase tracking-wider text-brand-200">
                {t("customers.balance")}
              </p>
              <p className="mt-1 text-3xl font-semibold tabular-nums">{formatMoney(data.balance)}</p>
              <div className="mt-3 flex gap-4 text-xs text-brand-100">
                <span>
                  {t("customers.totalCredit")}: <strong>{formatMoney(data.credit_total)}</strong>
                </span>
                <span>
                  {t("customers.totalRepaid")}: <strong>{formatMoney(data.repayment_total)}</strong>
                </span>
              </div>
            </div>

            <div className="rounded-xl border border-line p-3">
              <p className="text-sm font-semibold text-ink-900">{t("customers.newEntry")}</p>
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                <Field label={t("customers.entryType")}>
                  <Select
                    value={entryKind}
                    onChange={(event) => setEntryKind(event.target.value as "credit" | "repayment")}
                  >
                    <option value="credit">{t("customers.giveCredit")}</option>
                    <option value="repayment">{t("customers.repayment")}</option>
                  </Select>
                </Field>
                <Field label={t("common.amount")}>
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
                    placeholder="500"
                  />
                </Field>
                <Field label={t("customers.entryDate")}>
                  <Input
                    type="date"
                    value={entryDate}
                    onChange={(event) => setEntryDate(event.target.value || todayISO())}
                  />
                </Field>
                <Field label={t("common.notes")}>
                  <Input
                    value={note}
                    onChange={(event) => setNote(event.target.value)}
                    placeholder={t("common.optional")}
                  />
                </Field>
              </div>
              {formError ? (
                <p className="mt-2 rounded-lg bg-danger-50 px-3 py-2 text-sm text-danger-600">
                  {formError}
                </p>
              ) : null}
              <Button
                className="mt-3 w-full"
                onClick={() => void saveEntry()}
                disabled={saving || !amount}
              >
                {saving ? t("common.saving") : t("common.save")}
              </Button>
            </div>

            <div>
              <p className="mb-2 text-sm font-semibold text-ink-900">{t("customers.ledger")}</p>
              {data.entries.length === 0 ? (
                <p className="rounded-xl bg-canvas px-3 py-4 text-center text-sm text-ink-500">
                  {t("customers.noEntries")}
                </p>
              ) : (
                <ul className="divide-y divide-line rounded-xl border border-line">
                  {data.entries.map((entry) => (
                    <li key={entry.id} className="flex items-center gap-2 px-3 py-2.5">
                      <span
                        className={cn(
                          "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg",
                          entry.kind === "credit"
                            ? "bg-saffron-50 text-saffron-600"
                            : "bg-brand-50 text-brand-600",
                        )}
                      >
                        {entry.kind === "credit" ? (
                          <ArrowUpRight className="h-4 w-4" />
                        ) : (
                          <ArrowDownLeft className="h-4 w-4" />
                        )}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-ink-900">
                          {entry.kind === "credit" ? t("customers.credit") : t("customers.repayment")}
                        </p>
                        <p className="text-[11px] text-ink-500">
                          {formatDate(entry.occurred_on, lang)}
                          {entry.note ? ` · ${entry.note}` : ""}
                        </p>
                      </div>
                      <span
                        className={cn(
                          "text-sm font-semibold tabular-nums",
                          entry.kind === "credit" ? "text-saffron-700" : "text-brand-700",
                        )}
                      >
                        {entry.kind === "credit" ? "+" : "−"}
                        {formatMoney(entry.amount)}
                      </span>
                      <button
                        type="button"
                        aria-label={t("customers.deleteEntry")}
                        onClick={() => {
                          setDeleteEntryId(entry.id);
                          setDeleteOpen(true);
                        }}
                        className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-300 hover:bg-danger-50 hover:text-danger-500"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {data.entries.length === 0 ? (
              <Button
                variant="dangerSoft"
                size="sm"
                className="w-full"
                onClick={() => setDeleteOpen(true)}
              >
                <Trash2 className="h-4 w-4" /> {t("customers.deleteCustomer")}
              </Button>
            ) : null}
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={deleteOpen}
        title={deleteEntryId !== null ? t("customers.deleteEntry") : t("customers.deleteCustomer")}
        body={deleteEntryId !== null ? t("customers.deleteEntryBody") : t("customers.deleteCustomerBody")}
        confirmLabel={t("common.delete")}
        cancelLabel={t("common.cancel")}
        busy={busy}
        onConfirm={() => {
          if (deleteEntryId !== null) void deleteEntry();
          else void removeCustomer();
        }}
        onCancel={() => {
          setDeleteOpen(false);
          setDeleteEntryId(null);
        }}
      />
    </>
  );
}
