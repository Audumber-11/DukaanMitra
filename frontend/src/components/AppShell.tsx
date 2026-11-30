import { useEffect, useState } from "react";
import type { ComponentType } from "react";
import { createPortal } from "react-dom";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  History as HistoryIcon,
  LayoutDashboard,
  Menu,
  Mic,
  Package,
  ReceiptText,
  Settings as SettingsIcon,
  Store,
  TrendingUp,
  Users,
  Wallet,
  X,
} from "lucide-react";
import { LANGUAGES, useI18n } from "../lib/i18n";
import { useShop } from "../lib/shop";
import type { Lang } from "../lib/types";
import { cn } from "./ui";

interface NavItem {
  to: string;
  key: string;
  icon: ComponentType<{ className?: string }>;
  end?: boolean;
}

const NAV: NavItem[] = [
  { to: "/", key: "nav.dashboard", icon: LayoutDashboard, end: true },
  { to: "/voice", key: "nav.voice", icon: Mic },
  { to: "/sales", key: "nav.sales", icon: ReceiptText },
  { to: "/customers", key: "nav.customers", icon: Users },
  { to: "/inventory", key: "nav.inventory", icon: Package },
  { to: "/expenses", key: "nav.expenses", icon: Wallet },
  { to: "/reports", key: "nav.reports", icon: TrendingUp },
  { to: "/history", key: "nav.history", icon: HistoryIcon },
  { to: "/settings", key: "nav.settings", icon: SettingsIcon },
];

const MOBILE_PRIMARY = [NAV[0], NAV[2], NAV[3]];

function LanguagePills({ dark = false }: { dark?: boolean }) {
  const { lang, setLang } = useI18n();
  return (
    <div
      className={cn(
        "inline-flex w-full rounded-xl p-1",
        dark ? "bg-white/10" : "border border-line bg-white",
      )}
    >
      {LANGUAGES.map((option) => (
        <button
          key={option.value}
          type="button"
          onClick={() => setLang(option.value)}
          className={cn(
            "flex-1 rounded-lg px-2 py-1.5 text-xs font-semibold transition-colors",
            lang === option.value
              ? dark
                ? "bg-white text-brand-900"
                : "bg-brand-600 text-white"
              : dark
                ? "text-brand-100 hover:text-white"
                : "text-ink-500 hover:text-ink-900",
          )}
        >
          {option.short}
        </button>
      ))}
    </div>
  );
}

function Brand({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
  return (
    <div className="flex items-center gap-3">
      <span
        className={cn(
          "flex shrink-0 items-center justify-center rounded-2xl bg-brand-700 text-white",
          compact ? "h-9 w-9" : "h-11 w-11",
        )}
      >
        <Store className={compact ? "h-4 w-4" : "h-5 w-5"} />
      </span>
      <div className="min-w-0">
        <p className={cn("truncate font-semibold", compact ? "text-sm" : "text-[17px]")}>
          {t("common.appName")}
        </p>
        <p
          className={cn(
            "truncate",
            compact ? "text-[11px] text-ink-500" : "text-[11px] text-brand-200",
          )}
        >
          {t("common.tagline")}
        </p>
      </div>
    </div>
  );
}

export default function AppShell() {
  const { t, lang, setLang } = useI18n();
  const { settings } = useShop();
  const location = useLocation();
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    setDrawerOpen(false);
  }, [location.pathname]);

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    cn(
      "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-[14px] font-medium transition-colors",
      isActive
        ? "bg-white text-brand-900 shadow-sm"
        : "text-brand-100 hover:bg-white/10 hover:text-white",
    );

  return (
    <div className="min-h-dvh lg:flex">
      <aside className="sticky top-0 hidden h-dvh w-[268px] shrink-0 flex-col bg-brand-900 text-white lg:flex">
        <div className="px-5 pb-4 pt-6">
          <Brand />
          <div className="mt-4 rounded-xl border border-white/10 bg-white/5 px-3 py-2">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-brand-200">
              {t("settings.shopName")}
            </p>
            <p className="mt-0.5 truncate text-sm font-medium text-white">
              {settings?.shop_name ?? "—"}
            </p>
          </div>
        </div>

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 pb-4" aria-label="Main">
          {NAV.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink key={item.to} to={item.to} end={item.end} className={navLinkClass}>
                <Icon className="h-[18px] w-[18px] shrink-0" />
                <span className="truncate">{t(item.key)}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="space-y-3 border-t border-white/10 px-4 py-4">
          <NavLink
            to="/voice"
            className="flex items-center gap-3 rounded-xl bg-saffron-500 px-3 py-2.5 text-white transition-colors hover:bg-saffron-600"
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/20">
              <Mic className="h-4 w-4" />
            </span>
            <span className="min-w-0">
              <span className="block truncate text-sm font-semibold">{t("dashboard.talkNow")}</span>
              <span className="block truncate text-[11px] text-white/80">{t("voice.subtitle")}</span>
            </span>
          </NavLink>
          <LanguagePills dark />
          <p className="text-[11px] text-brand-200/70">DukaanMitra v1.0 · SQLite</p>
        </div>
      </aside>

      <div className="flex min-h-dvh flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-line bg-canvas/95 px-4 py-3 backdrop-blur lg:hidden">
          <Brand compact />
          <div className="flex items-center gap-2">
            <select
              value={lang}
              onChange={(event) => setLang(event.target.value as Lang)}
              aria-label={t("settings.language")}
              className="h-9 rounded-lg border border-line bg-white px-2 text-xs font-semibold text-ink-700"
            >
              {LANGUAGES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.short}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label={t("nav.menu")}
              className="flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-white text-ink-700"
            >
              <Menu className="h-5 w-5" />
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-28 pt-4 sm:px-6 lg:pb-10 lg:pt-8">
          <Outlet />
        </main>
      </div>

      <nav
        className="safe-bottom fixed inset-x-0 bottom-0 z-40 border-t border-line bg-white/95 backdrop-blur lg:hidden"
        aria-label="Mobile"
      >
        <div className="mx-auto grid max-w-lg grid-cols-5 items-end px-2 pb-1.5 pt-1.5">
          {MOBILE_PRIMARY.slice(0, 2).map((item) => (
            <BottomNavItem key={item.to} item={item} />
          ))}

          <NavLink to="/voice" className="flex flex-col items-center gap-0.5">
            {({ isActive }) => (
              <>
                <span
                  className={cn(
                    "-mt-6 flex h-14 w-14 items-center justify-center rounded-full border-4 border-white text-white shadow-lg transition-colors",
                    isActive ? "bg-saffron-500" : "bg-brand-600",
                  )}
                >
                  <Mic className="h-6 w-6" />
                </span>
                <span className="text-[10px] font-semibold text-ink-700">{t("nav.voice")}</span>
              </>
            )}
          </NavLink>

          <BottomNavItem item={MOBILE_PRIMARY[2]} />

          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="flex flex-col items-center gap-1 py-1.5 text-ink-500"
          >
            <Menu className="h-5 w-5" />
            <span className="text-[10px] font-semibold">{t("nav.more")}</span>
          </button>
        </div>
      </nav>

      {drawerOpen
        ? createPortal(
            <div className="fixed inset-0 z-[60] lg:hidden">
              <div
                className="absolute inset-0 bg-ink-900/45"
                onClick={() => setDrawerOpen(false)}
              />
              <div className="dm-rise absolute right-0 top-0 flex h-full w-[86%] max-w-xs flex-col bg-white shadow-xl">
                <div className="flex items-center justify-between border-b border-line px-4 py-4">
                  <Brand compact />
                  <button
                    type="button"
                    onClick={() => setDrawerOpen(false)}
                    aria-label={t("common.close")}
                    className="flex h-9 w-9 items-center justify-center rounded-lg text-ink-500 hover:bg-canvas"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>
                <div className="border-b border-line px-4 py-3">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-500">
                    {t("settings.shopName")}
                  </p>
                  <p className="truncate text-sm font-medium">{settings?.shop_name ?? "—"}</p>
                </div>
                <nav className="flex-1 space-y-0.5 overflow-y-auto p-3">
                  {NAV.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        end={item.end}
                        className={({ isActive }) =>
                          cn(
                            "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium",
                            isActive
                              ? "bg-brand-50 text-brand-700"
                              : "text-ink-700 hover:bg-canvas",
                          )
                        }
                      >
                        <Icon className="h-[18px] w-[18px]" />
                        {t(item.key)}
                      </NavLink>
                    );
                  })}
                </nav>
                <div className="border-t border-line p-4">
                  <LanguagePills />
                </div>
              </div>
            </div>,
            document.body,
          )
        : null}
    </div>
  );
}

function BottomNavItem({ item }: { item: NavItem }) {
  const { t } = useI18n();
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      end={item.end}
      className={({ isActive }) =>
        cn(
          "flex flex-col items-center gap-1 py-1.5 text-[10px] font-semibold",
          isActive ? "text-brand-700" : "text-ink-500",
        )
      }
    >
      <Icon className="h-5 w-5" />
      {t(item.key)}
    </NavLink>
  );
}
