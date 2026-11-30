import { createContext, useContext, useEffect, useMemo, useRef } from "react";
import type { ReactNode } from "react";
import { api } from "./api";
import { hasStoredLanguage, useI18n } from "./i18n";
import { useApi } from "./useApi";
import type { Settings } from "./types";

interface ShopValue {
  settings: Settings | null;
  loading: boolean;
  error: string | null;
  networkError: boolean;
  reload: () => void;
}

const ShopContext = createContext<ShopValue | null>(null);

export function ShopProvider({ children }: { children: ReactNode }) {
  const { data, loading, error, networkError, reload } = useApi<Settings>(
    () => api.get<Settings>("/settings"),
    [],
  );
  const { setLang } = useI18n();
  const applied = useRef(false);

  useEffect(() => {
    if (!data || applied.current) return;
    applied.current = true;
    if (!hasStoredLanguage() && data.language) setLang(data.language);
  }, [data, setLang]);

  const value = useMemo(
    () => ({ settings: data, loading, error, networkError, reload }),
    [data, loading, error, networkError, reload],
  );

  return <ShopContext.Provider value={value}>{children}</ShopContext.Provider>;
}

export function useShop(): ShopValue {
  const context = useContext(ShopContext);
  if (!context) throw new Error("useShop must be used inside ShopProvider");
  return context;
}
