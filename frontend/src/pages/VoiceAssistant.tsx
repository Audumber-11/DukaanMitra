import { useEffect, useMemo, useRef, useState } from "react";
import { Loader2, Mic, Send, Volume2 } from "lucide-react";
import { api } from "../lib/api";
import { formatDate, formatMoney, formatQty, formatTime } from "../lib/format";
import { useApi } from "../lib/useApi";
import { LANGUAGES, useI18n } from "../lib/i18n";
import type { Intent, Lang, VoiceHistoryItem, VoiceResponse } from "../lib/types";
import {
  Badge,
  Button,
  ErrorBanner,
  LoadingBlock,
  PageHeader,
  SectionCard,
  Switch,
  Textarea,
  cn,
} from "../components/ui";
import {
  createRecognizer,
  isSpeechSynthesisSupported,
  isSpeechSupported,
  speak,
  stopSpeaking,
  transcriptFromEvent,
  type Recognizer,
} from "../lib/speech";

const INTENT_KEYS: Record<Intent, string> = {
  sale: "intent.intentSale",
  expense: "intent.intentExpense",
  credit: "intent.intentCredit",
  repayment: "intent.intentRepayment",
  stock_in: "intent.intentStock",
  query_sales: "intent.intentQuerySales",
  query_customer_sales: "intent.intentQueryCustomerSales",
  query_due: "intent.intentQueryDue",
  query_expense: "intent.intentQueryExpense",
  query_profit: "intent.intentQueryProfit",
  query_top_products: "intent.intentQueryTopProducts",
  query_pending_customers: "intent.intentQueryPending",
  query_inventory: "intent.intentQueryInventory",
  report: "intent.intentReport",
  unknown: "intent.intentUnknown",
};

const STATUS_KEYS: Record<string, string> = {
  preview: "voice.statusPreview",
  autosaved: "voice.statusAutoSaved",
  executed: "voice.statusExecuted",
  clarification: "voice.statusClarification",
  answered: "voice.statusAnswered",
  failed: "voice.statusFailed",
  duplicate: "voice.statusDuplicate",
};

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

export default function VoicePage() {
  const { t, lang, setLang } = useI18n();
  const speechSupported = useMemo(() => isSpeechSupported(), []);
  const ttsSupported = useMemo(() => isSpeechSynthesisSupported(), []);

  const [transcript, setTranscript] = useState("");
  const [interim, setInterim] = useState("");
  const [listening, setListening] = useState(false);
  const [autoSend, setAutoSend] = useState(false);
  const [busy, setBusy] = useState(false);
  const [response, setResponse] = useState<VoiceResponse | null>(null);
  const [lastSent, setLastSent] = useState("");
  const [interactionError, setInteractionError] = useState<string | null>(null);
  const [speakEnabled, setSpeakEnabled] = useState(true);
  const [historyVersion, setHistoryVersion] = useState(0);

  const recognizerRef = useRef<Recognizer | null>(null);

  const examples = useApi<{ examples: string[] }>(
    () => api.get<{ examples: string[] }>(`/voice/examples?language=${lang}`),
    [lang, historyVersion],
  );
  const history = useApi<{ items: VoiceHistoryItem[] }>(
    () => api.get<{ items: VoiceHistoryItem[] }>("/voice/history?limit=8"),
    [historyVersion],
  );

  useEffect(() => {
    if (ttsSupported) window.speechSynthesis.getVoices();
  }, [ttsSupported]);

  useEffect(() => {
    return () => {
      recognizerRef.current?.abort();
      stopSpeaking();
    };
  }, []);

  useEffect(() => {
    if (listening) return;
    if (!autoSend || !transcript.trim()) return;
    setAutoSend(false);
    void send(transcript);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [listening, autoSend, transcript]);

  const resetConversation = () => {
    stopSpeaking();
    setResponse(null);
    setTranscript("");
    setInterim("");
    setInteractionError(null);
  };

  const send = async (text: string) => {
    const cleaned = text.trim();
    if (!cleaned || busy) return;
    setBusy(true);
    setInteractionError(null);
    setLastSent(cleaned);
    try {
      const result = await api.post<VoiceResponse>("/voice/command", {
        transcript: cleaned,
        language: lang,
        confirm: false,
      });
      setResponse(result);
      setTranscript(cleaned);
      if (speakEnabled) speak(result.spoken, lang);
      setHistoryVersion((value) => value + 1);
    } catch (caught) {
      setInteractionError(caught instanceof Error ? caught.message : t("common.errorGeneric"));
    } finally {
      setBusy(false);
    }
  };

  const startListening = () => {
    if (!speechSupported || listening || busy) return;
    const recognizer = createRecognizer(lang);
    if (!recognizer) {
      setInteractionError(t("voice.unsupportedTitle"));
      return;
    }
    stopSpeaking();
    setResponse(null);
    setTranscript("");
    setInterim("");
    setInteractionError(null);
    setAutoSend(false);
    recognizerRef.current = recognizer;

    recognizer.onstart = () => setListening(true);
    recognizer.onresult = (event) => {
      const { finalText, interimText } = transcriptFromEvent(event);
      if (interimText) setInterim(interimText);
      if (finalText) {
        setTranscript(finalText);
        setInterim("");
        setAutoSend(true);
      }
    };
    recognizer.onerror = (event) => {
      setListening(false);
      setAutoSend(false);
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        setInteractionError(t("voice.permissionDenied"));
      } else if (event.error === "no-speech") {
        setInteractionError(t("voice.noSpeech"));
      } else if (event.error !== "aborted") {
        setInteractionError(t("voice.listeningError"));
      }
    };
    recognizer.onend = () => setListening(false);

    try {
      recognizer.start();
    } catch {
      setListening(false);
      setInteractionError(t("voice.listeningError"));
    }
  };

  const stopListening = () => {
    recognizerRef.current?.stop();
    setListening(false);
    setAutoSend(false);
  };

  const changeLanguage = (next: Lang) => {
    if (listening) stopListening();
    setLang(next);
    setResponse(null);
    setTranscript("");
    setInterim("");
    setInteractionError(null);
  };

  const chips = useMemo(() => {
    if (!response) return [] as { label: string; value: string }[];
    const entities = response.entities;
    const items: { label: string; value: string }[] = [];
    if (entities.amount) items.push({ label: t("common.amount"), value: formatMoney(entities.amount) });
    if (entities.total) items.push({ label: t("sales.saleTotal"), value: formatMoney(entities.total) });
    if (entities.customer_name)
      items.push({ label: t("nav.customers"), value: entities.customer_name });
    if (entities.product_name)
      items.push({ label: t("inventory.productName"), value: entities.product_name });
    if (entities.quantity)
      items.push({
        label: t("common.quantity"),
        value: formatQty(entities.quantity, entities.unit),
      });
    if (entities.items.length > 0) {
      items.push({
        label: t("voice.items"),
        value: entities.items
          .map((line) => `${line.product_name} × ${formatQty(line.quantity, line.unit)}`)
          .join(", "),
      });
    }
    if (entities.expenses.length > 0) {
      items.push({
        label: t("nav.expenses"),
        value: entities.expenses
          .map((line) => `${line.category} ${formatMoney(line.amount)}`)
          .join(", "),
      });
    }
    if (entities.payments.length > 0) {
      items.push({
        label: t("voice.payment"),
        value: entities.payments
          .map((line) => `${line.method} ${formatMoney(line.amount)}`)
          .join(", "),
      });
    } else if (entities.payment_status) {
      items.push({
        label: t("sales.paymentStatus"),
        value: t(
          entities.payment_status === "paid"
            ? "sales.paid"
            : entities.payment_status === "partial"
              ? "sales.partial"
              : "sales.unpaid",
        ),
      });
    }
    if (entities.category)
      items.push({
        label: t("common.category"),
        value: t(CATEGORY_KEYS[entities.category] ?? "expenses.other"),
      });
    if (entities.date) items.push({ label: t("common.date"), value: formatDate(entities.date, lang) });
    return items;
  }, [response, t, lang]);

  const responseTone = !response
    ? "neutral"
    : response.executed || response.understood
      ? "brand"
      : "danger";

  return (
    <div className="space-y-4 sm:space-y-5">
      <PageHeader
        title={t("voice.title")}
        subtitle={t("voice.subtitle")}
        actions={
          ttsSupported ? (
            <Switch
              checked={speakEnabled}
              onChange={(checked) => {
                setSpeakEnabled(checked);
                if (!checked) stopSpeaking();
              }}
              label={t("voice.speakReplies")}
            />
          ) : null
        }
      />

      <div className="grid gap-4 lg:grid-cols-[1.1fr_0.9fr] sm:gap-5">
        <div className="space-y-4 sm:space-y-5">
          <section className="relative overflow-hidden rounded-3xl bg-brand-900 px-5 py-6 text-white sm:px-7 sm:py-8">
            <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-white/5" />
            <div className="pointer-events-none absolute -bottom-24 -left-16 h-56 w-56 rounded-full bg-brand-500/20" />
            <div className="relative flex flex-col items-center text-center">
              <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-brand-200">
                {t("common.appName")}
              </p>
              <h2 className="mt-1.5 text-xl font-semibold sm:text-2xl">{t("common.tagline")}</h2>
              <p className="mt-1 max-w-sm text-sm text-brand-100/90">{t("voice.subtitle")}</p>

              <div className="mt-4 inline-flex rounded-full bg-white/10 p-1">
                {LANGUAGES.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    onClick={() => changeLanguage(option.value)}
                    className={cn(
                      "rounded-full px-3 py-1.5 text-xs font-semibold transition-colors",
                      lang === option.value
                        ? "bg-white text-brand-900"
                        : "text-brand-100 hover:text-white",
                    )}
                  >
                    {option.label}
                  </button>
                ))}
              </div>

              <div className="relative mt-6 flex h-28 w-28 items-center justify-center">
                {listening ? (
                  <>
                    <span className="dm-pulse-ring absolute h-24 w-24 rounded-full bg-saffron-500/50" />
                    <span className="absolute h-24 w-24 rounded-full border-2 border-saffron-100/40" />
                  </>
                ) : null}
                <button
                  type="button"
                  onClick={listening ? stopListening : startListening}
                  disabled={!speechSupported || busy}
                  aria-label={listening ? t("voice.stopListening") : t("voice.tapToSpeak")}
                  className={cn(
                    "relative flex h-24 w-24 items-center justify-center rounded-full shadow-xl transition-transform",
                    listening
                      ? "bg-saffron-500 text-white"
                      : "bg-white text-brand-700 hover:scale-[1.03]",
                    (!speechSupported || busy) && "cursor-not-allowed opacity-50",
                  )}
                >
                  <Mic className="h-10 w-10" />
                </button>
              </div>

              <p className="mt-3 text-sm font-semibold">
                {busy
                  ? t("voice.working")
                  : listening
                    ? t("voice.listening")
                    : t("voice.tapToSpeak")}
              </p>

              <div className="mt-2 flex items-center gap-2 rounded-full bg-white/10 px-3 py-1.5 text-[11px] text-brand-100">
                <span
                  className={cn(
                    "h-1.5 w-1.5 rounded-full",
                    listening || busy ? "animate-pulse bg-saffron-400" : "bg-brand-200/50",
                  )}
                />
                <span>{busy ? t("voice.saving") : t("voice.noConfirmNeeded")}</span>
              </div>

              {interim || (transcript && !response) ? (
                <p className="mt-2 max-w-md rounded-xl bg-white/10 px-3 py-2 text-sm text-white">
                  {interim || transcript}
                </p>
              ) : null}

              {!speechSupported ? (
                <div className="mt-4 max-w-md rounded-xl border border-saffron-500/30 bg-saffron-500/15 px-4 py-3 text-left">
                  <p className="text-sm font-semibold text-saffron-100">
                    {t("voice.unsupportedTitle")}
                  </p>
                  <p className="mt-1 text-xs leading-relaxed text-saffron-100/90">
                    {t("voice.unsupportedBody")}
                  </p>
                </div>
              ) : (
                <p className="mt-2 max-w-xs text-[11px] text-brand-200">{t("voice.hintSpeak")}</p>
              )}
            </div>
          </section>

          <SectionCard title={t("voice.manualTitle")}>
            <div className="space-y-3">
              <Textarea
                rows={3}
                value={transcript}
                onChange={(event) => {
                  setTranscript(event.target.value);
                  setInteractionError(null);
                }}
                onKeyDown={(event) => {
                  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
                    event.preventDefault();
                    void send(transcript);
                  }
                }}
                placeholder={t("voice.manualPlaceholder")}
                aria-label={t("voice.manualTitle")}
              />
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs text-ink-500">{t("voice.hintSpeak")}</p>
                <Button onClick={() => void send(transcript)} disabled={busy || !transcript.trim()}>
                  {busy ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Send className="h-4 w-4" />
                  )}
                  {t("voice.send")}
                </Button>
              </div>
              {interactionError ? (
                <p className="rounded-lg bg-danger-50 px-3 py-2 text-sm text-danger-600">
                  {interactionError}
                </p>
              ) : null}
            </div>
          </SectionCard>
        </div>

        <div className="space-y-4 sm:space-y-5">
          <SectionCard
            title={t("voice.assistant")}
            action={
              response ? (
                <Badge tone={responseTone as "neutral" | "brand" | "saffron" | "danger"}>
                  {t(INTENT_KEYS[response.intent] ?? "intent.intentUnknown")}
                </Badge>
              ) : null
            }
          >
            {!response ? (
              <div>
                <p className="text-sm text-ink-500">{t("voice.hintSpeak")}</p>
                <p className="mt-4 text-[11px] font-semibold uppercase tracking-wider text-ink-500">
                  {t("voice.examples")}
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {(examples.data?.examples ?? []).map((example) => (
                    <button
                      key={example}
                      type="button"
                      onClick={() => {
                        setTranscript(example);
                        void send(example);
                      }}
                      className="rounded-full border border-line bg-canvas px-3 py-1.5 text-left text-xs font-medium text-ink-700 transition-colors hover:border-brand-200 hover:bg-brand-50"
                    >
                      {example}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                <div className="rounded-xl bg-canvas px-3 py-2">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-500">
                    {t("voice.yourCommand")}
                  </p>
                  <p className="mt-0.5 text-sm text-ink-700">{lastSent || transcript}</p>
                </div>

                <div
                  className={cn(
                    "rounded-xl border px-3 py-3 text-[15px] font-medium leading-relaxed",
                    response.needs_confirmation
                      ? "border-saffron-100 bg-saffron-50 text-saffron-700"
                      : response.executed || response.understood
                        ? "border-brand-100 bg-brand-50/70 text-brand-900"
                        : "border-danger-100 bg-danger-50 text-danger-600",
                  )}
                >
                  {response.message}
                </div>

                {chips.length > 0 ? (
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-500">
                      {t("voice.interpreted")}
                    </p>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {chips.map((chip) => (
                        <span
                          key={chip.label}
                          className="inline-flex items-center gap-1 rounded-lg border border-line bg-white px-2 py-1 text-[11px]"
                        >
                          <span className="text-ink-500">{chip.label}:</span>
                          <span className="font-semibold text-ink-900">{chip.value}</span>
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null}

                <div className="flex flex-wrap items-center gap-2">
                  {response.auto_saved ? (
                    <Badge tone="brand">{t("voice.autoSaved")}</Badge>
                  ) : response.executed ? (
                    <Badge tone="brand">{t("voice.recorded")}</Badge>
                  ) : null}
                  {response.duplicate ? (
                    <Badge tone="saffron">{t("voice.statusDuplicate")}</Badge>
                  ) : null}
                  {response.intent.startsWith("query") || response.intent === "report" ? (
                    <Badge tone="info">{t("voice.queryBadge")}</Badge>
                  ) : null}
                  <Button variant="soft" size="sm" onClick={resetConversation}>
                    {t("voice.tryAgain")}
                  </Button>
                  {ttsSupported && response.spoken ? (
                    <Button variant="ghost" size="sm" onClick={() => speak(response.spoken, lang)}>
                      <Volume2 className="h-4 w-4" />
                      {t("common.speak")}
                    </Button>
                  ) : null}
                </div>

                {!response.understood && response.intent !== "unknown" ? (
                  <p className="text-xs text-ink-500">
                    {t("voice.details")}: {response.missing.join(", ")}
                  </p>
                ) : null}
              </div>
            )}
          </SectionCard>

          <SectionCard
            title={t("voice.recent")}
            action={<Badge tone="neutral">{history.data?.items.length ?? 0}</Badge>}
            contentClassName="p-0"
          >
            {history.loading && !history.data ? (
              <LoadingBlock />
            ) : history.error ? (
              <div className="p-4">
                <ErrorBanner
                  message={history.error}
                  networkError={history.networkError}
                  onRetry={history.reload}
                />
              </div>
            ) : (history.data?.items.length ?? 0) === 0 ? (
              <p className="px-4 py-6 text-center text-sm text-ink-500">{t("voice.noRecent")}</p>
            ) : (
              <ul className="divide-y divide-line">
                {history.data?.items.map((item) => (
                  <li key={item.id} className="px-4 py-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <p className="min-w-0 flex-1 truncate text-sm font-medium text-ink-900">
                        {item.transcript}
                      </p>
                      <Badge
                        tone={
                          item.status === "executed" || item.status === "answered"
                            ? "brand"
                            : item.status === "failed"
                              ? "danger"
                              : item.status === "clarification"
                                ? "saffron"
                                : "neutral"
                        }
                      >
                        {t(STATUS_KEYS[item.status] ?? "voice.statusPreview")}
                      </Badge>
                    </div>
                    <p className="mt-0.5 line-clamp-2 text-xs text-ink-500">
                      {item.response_text}
                    </p>
                    <p className="mt-1 text-[10px] text-ink-300">
                      {formatTime(item.created_at, lang)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </SectionCard>
        </div>
      </div>

      <p className="px-1 text-[11px] leading-relaxed text-ink-500">
        {t("voice.noConfirmNeeded")}
      </p>
    </div>
  );
}
