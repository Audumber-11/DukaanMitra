import { useEffect, useState } from "react";
import { Database, Info, RefreshCw, Trash2, Volume2, VolumeX } from "lucide-react";
import { api } from "../lib/api";
import { useShop } from "../lib/shop";
import { LANGUAGES, useI18n } from "../lib/i18n";
import { isSpeechSupported } from "../lib/speech";
import type { Lang } from "../lib/types";
import {
  Badge,
  Button,
  ConfirmDialog,
  ErrorBanner,
  Field,
  Input,
  LoadingBlock,
  PageHeader,
  SectionCard,
  Select,
  cn,
  useToast,
} from "../components/ui";

export default function SettingsPage() {
  const { t, lang, setLang } = useI18n();
  const { settings, loading, error, networkError, reload } = useShop();
  const { notify } = useToast();

  const [shopName, setShopName] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [saving, setSaving] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [demoDialog, setDemoDialog] = useState<"load" | "remove" | null>(null);
  const [resetDialog, setResetDialog] = useState(false);

  const voiceAvailable = isSpeechSupported();

  useEffect(() => {
    if (!settings) return;
    setShopName(settings.shop_name);
    setOwnerName(settings.owner_name);
  }, [settings]);

  const saveProfile = async () => {
    if (!shopName.trim()) {
      notify(t("common.errorGeneric"), "error");
      return;
    }
    setSaving(true);
    try {
      await api.patch("/settings", {
        shop_name: shopName.trim(),
        owner_name: ownerName.trim(),
        language: lang,
      });
      notify(t("settings.profileSaved"));
      reload();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setSaving(false);
    }
  };

  const runDemoAction = async () => {
    if (!demoDialog) return;
    setDemoBusy(true);
    try {
      if (demoDialog === "load") {
        await api.post("/settings/demo-data");
        notify(t("dashboard.demoLoaded"));
      } else {
        await api.del("/settings/demo-data");
        notify(t("common.delete"));
      }
      setDemoDialog(null);
      reload();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setDemoBusy(false);
    }
  };

  const resetData = async () => {
    setDemoBusy(true);
    try {
      await api.post("/settings/reset");
      notify(t("settings.resetDone"));
      setResetDialog(false);
      reload();
    } catch (caught) {
      notify(caught instanceof Error ? caught.message : t("common.errorGeneric"), "error");
    } finally {
      setDemoBusy(false);
    }
  };

  const countRows: { key: string; label: string; value: number }[] = settings
    ? [
        { key: "products", label: t("nav.inventory"), value: settings.counts.products },
        { key: "customers", label: t("nav.customers"), value: settings.counts.customers },
        { key: "sales", label: t("nav.sales"), value: settings.counts.sales },
        { key: "expenses", label: t("nav.expenses"), value: settings.counts.expenses },
        { key: "credit", label: t("customers.ledger"), value: settings.counts.credit_entries },
        { key: "voice", label: t("nav.voice"), value: settings.counts.voice_commands },
      ]
    : [];

  return (
    <div>
      <PageHeader title={t("settings.title")} subtitle={t("settings.subtitle")} />

      {networkError || error ? (
        <ErrorBanner message={error ?? ""} networkError={networkError} onRetry={reload} className="mb-4" />
      ) : null}

      {loading && !settings ? <LoadingBlock /> : null}

      {settings ? (
        <div className="space-y-4 sm:space-y-5">
          <SectionCard title={t("settings.shopProfile")}>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={t("settings.shopName")} required>
                <Input value={shopName} onChange={(event) => setShopName(event.target.value)} />
              </Field>
              <Field label={t("settings.ownerName")}>
                <Input
                  value={ownerName}
                  onChange={(event) => setOwnerName(event.target.value)}
                  placeholder={t("common.optional")}
                />
              </Field>
              <Field label={t("settings.language")}>
                <Select
                  value={lang}
                  onChange={(event) => setLang(event.target.value as Lang)}
                >
                  {LANGUAGES.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </Select>
              </Field>
              <div className="flex items-end">
                <Button
                  className="w-full"
                  onClick={() => void saveProfile()}
                  disabled={saving}
                >
                  {saving ? t("common.saving") : t("settings.saveProfile")}
                </Button>
              </div>
            </div>
          </SectionCard>

          <div className="grid gap-4 lg:grid-cols-2 sm:gap-5">
            <SectionCard
              title={t("settings.demoData")}
              action={
                settings.demo_data_present ? (
                  <Badge tone="saffron">{t("common.demoBadge")}</Badge>
                ) : null
              }
            >
              <p className="text-sm leading-relaxed text-ink-500">{t("settings.demoExplain")}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {settings.demo_data_present ? (
                  <Button
                    variant="dangerSoft"
                    onClick={() => setDemoDialog("remove")}
                    disabled={demoBusy}
                  >
                    <Trash2 className="h-4 w-4" /> {t("settings.removeDemoData")}
                  </Button>
                ) : (
                  <Button
                    variant="soft"
                    onClick={() => setDemoDialog("load")}
                    disabled={demoBusy}
                  >
                    <Database className="h-4 w-4" /> {t("settings.loadDemoData")}
                  </Button>
                )}
                <Button variant="ghost" onClick={reload} disabled={demoBusy}>
                  <RefreshCw className="h-4 w-4" /> {t("common.refresh")}
                </Button>
              </div>
            </SectionCard>

            <SectionCard title={t("settings.dataCounts")}>
              <div className="grid grid-cols-2 gap-2">
                {countRows.map((row) => (
                  <div
                    key={row.key}
                    className="rounded-xl border border-line bg-canvas/50 px-3 py-2"
                  >
                    <p className="text-[10px] uppercase tracking-wider text-ink-500">{row.label}</p>
                    <p className="text-lg font-semibold tabular-nums text-ink-900">{row.value}</p>
                  </div>
                ))}
              </div>
            </SectionCard>
          </div>

          <SectionCard title={t("settings.resetData")}>
            <p className="text-sm leading-relaxed text-ink-500">{t("settings.resetExplain")}</p>
            <Button
              variant="danger"
              className="mt-3"
              onClick={() => setResetDialog(true)}
              disabled={demoBusy}
            >
              <Trash2 className="h-4 w-4" /> {t("settings.resetData")}
            </Button>
          </SectionCard>

          <SectionCard title={t("settings.about")}>
            <p className="text-sm leading-relaxed text-ink-500">{t("settings.aboutBody")}</p>
            <div className="mt-3 grid gap-2 text-sm sm:grid-cols-3">
              <div className="flex items-center gap-2 rounded-xl border border-line px-3 py-2">
                <Info className="h-4 w-4 text-brand-600" />
                <span className="text-ink-500">{t("settings.version")}</span>
                <span className="ml-auto font-semibold">1.0.0</span>
              </div>
              <div
                className={cn(
                  "flex items-center gap-2 rounded-xl border px-3 py-2",
                  voiceAvailable ? "border-brand-100 bg-brand-50/50" : "border-saffron-100 bg-saffron-50",
                )}
              >
                {voiceAvailable ? (
                  <Volume2 className="h-4 w-4 text-brand-600" />
                ) : (
                  <VolumeX className="h-4 w-4 text-saffron-600" />
                )}
                <span className="text-ink-500">{t("settings.voiceSupport")}</span>
                <span className="ml-auto text-right text-xs font-semibold">
                  {voiceAvailable ? t("settings.voiceSupportYes") : t("settings.voiceSupportNo")}
                </span>
              </div>
              <div className="flex items-center gap-2 rounded-xl border border-line px-3 py-2">
                <Database className="h-4 w-4 text-info-600" />
                <span className="text-ink-500">SQLite</span>
                <span className="ml-auto text-xs font-semibold">DukaanMitra</span>
              </div>
            </div>
          </SectionCard>
        </div>
      ) : null}

      <ConfirmDialog
        open={demoDialog !== null}
        title={demoDialog === "remove" ? t("settings.removeDemoData") : t("settings.confirmLoadDemo")}
        body={demoDialog === "remove" ? t("settings.demoRemoveConfirm") : t("settings.confirmLoadDemoBody")}
        confirmLabel={demoDialog === "remove" ? t("common.delete") : t("settings.loadDemoData")}
        cancelLabel={t("common.cancel")}
        tone={demoDialog === "remove" ? "danger" : "primary"}
        busy={demoBusy}
        onConfirm={() => void runDemoAction()}
        onCancel={() => setDemoDialog(null)}
      />

      <ConfirmDialog
        open={resetDialog}
        title={t("settings.resetConfirmTitle")}
        body={t("settings.resetConfirmBody")}
        confirmLabel={t("common.delete")}
        cancelLabel={t("common.cancel")}
        busy={demoBusy}
        onConfirm={() => void resetData()}
        onCancel={() => setResetDialog(false)}
      />
    </div>
  );
}
