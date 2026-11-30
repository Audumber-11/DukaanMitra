export type Lang = "mr" | "hi" | "en";

export type Intent =
  | "sale"
  | "expense"
  | "credit"
  | "repayment"
  | "stock_in"
  | "query_sales"
  | "query_customer_sales"
  | "query_due"
  | "query_expense"
  | "query_profit"
  | "query_top_products"
  | "query_pending_customers"
  | "query_inventory"
  | "report"
  | "unknown";

export type ProfitBasis = "exact" | "estimated" | "unavailable";
export type PaymentStatus = "paid" | "partial" | "unpaid";
export type PaymentMethod = "cash" | "upi" | "card" | "digital" | "other" | "unspecified" | "mixed" | "credit";

export interface Shop {
  shop_name: string;
  owner_name: string;
  language: Lang;
}

export interface Product {
  id: number;
  name: string;
  category: string;
  purchase_price: number;
  selling_price: number;
  stock_qty: number;
  unit: string;
  low_stock_threshold: number;
  is_low_stock: boolean;
  stock_value: number;
  margin: number;
  is_demo: boolean;
  created_at: string;
}

export interface ProductListResponse {
  items: Product[];
  count: number;
  total_inventory_value: number;
  low_stock_count: number;
  categories: string[];
}

export interface Customer {
  id: number;
  name: string;
  phone: string | null;
  balance: number;
  has_due: boolean;
  advance?: number;
  is_demo: boolean;
  created_at: string;
}

export interface CustomerListResponse {
  items: Customer[];
  count: number;
  total_outstanding: number;
  customers_with_dues: number;
}

export interface CreditEntry {
  id: number;
  customer_id: number;
  kind: "credit" | "repayment";
  amount: number;
  method: string | null;
  sale_id: number | null;
  note: string | null;
  occurred_on: string;
  source: string;
  created_at: string;
}

export interface CustomerSale {
  id: number;
  sale_date: string;
  total_amount: number;
  payment_status: PaymentStatus;
  credit_amount: number;
  status: string;
}

export interface CustomerDetail extends Customer {
  credit_total: number;
  repayment_total: number;
  entries: CreditEntry[];
  sales: CustomerSale[];
}

export interface SaleItem {
  id: number;
  product_id: number | null;
  product_name: string;
  quantity: number;
  unit: string;
  unit_price: number;
  unit_cost: number;
  line_total: number;
}

export interface SalePayment {
  id: number;
  method: string;
  amount: number;
}

export interface Sale {
  id: number;
  sale_date: string;
  total_amount: number;
  amount_paid: number;
  credit_amount: number;
  payment_status: PaymentStatus;
  payment_method: string;
  customer_id: number | null;
  customer_name: string | null;
  item_count: number;
  note: string | null;
  source: string;
  status: "completed" | "cancelled";
  is_demo: boolean;
  created_at: string;
  items: SaleItem[];
  payments: SalePayment[];
}

export interface SaleListResponse {
  items: Sale[];
  count: number;
  totals: {
    revenue: number;
    collected: number;
    credit: number;
    sales_count: number;
    cancelled_count: number;
  };
}

export interface Expense {
  id: number;
  category: string;
  amount: number;
  expense_date: string;
  description: string | null;
  source: string;
  is_demo: boolean;
  created_at: string;
}

export interface ExpenseListResponse {
  items: Expense[];
  total: number;
  count: number;
  categories: string[];
  custom_categories?: string[];
}

export interface CategoryTotal {
  category: string;
  total: number;
  share?: number;
}

export interface ProductSalesTotal {
  product_name: string;
  unit: string;
  quantity: number;
  revenue: number;
}

export interface MethodTotal {
  method: string;
  total: number;
}

export interface Summary {
  start_date: string;
  end_date: string;
  sales_total: number;
  sales_count: number;
  collected_total: number;
  cash_received: number;
  digital_received: number;
  credit_sales: number;
  payments_by_method: MethodTotal[];
  expenses_total: number;
  expenses_count: number;
  cogs: number;
  gross_profit: number | null;
  profit_basis: ProfitBasis;
  profit_is_estimate: boolean;
  profit_available: boolean;
  net_profit: number | null;
  net_result_label: "exact" | "estimated" | "unavailable";
  credit_given: number;
  repayments: number;
  credit_entries: number;
  outstanding_total: number;
  customers_with_dues: number;
  transaction_count: number;
  sales_by_product: ProductSalesTotal[];
  top_products: ProductSalesTotal[];
  expenses_by_category: CategoryTotal[];
  top_expense_categories: CategoryTotal[];
  inventory_items: number;
  inventory_value: number;
  low_stock_count: number;
}

export interface LowStockProduct {
  id: number;
  name: string;
  unit: string;
  stock_qty: number;
  low_stock_threshold: number;
  category: string;
}

export interface RecentTransaction {
  key: string;
  kind: "sale" | "expense" | "credit" | "repayment";
  ref_id: number;
  date: string;
  created_at: string;
  amount: number;
  direction: "in" | "out" | "neutral";
  item_count?: number;
  status: string;
  source: string;
  category?: string;
  customer_name?: string;
  customer_id?: number;
  balance_after?: number;
  payment_status?: PaymentStatus;
  payment_method?: string;
}

export interface ChartPoint {
  date: string;
  sales: number;
  expenses: number;
}

export interface Dashboard extends Summary {
  date: string;
  today: string;
  customers_total: number;
  low_stock: LowStockProduct[];
  recent_transactions: RecentTransaction[];
  sales_chart: ChartPoint[];
  has_data: boolean;
  demo_data_present: boolean;
  shop: Shop;
}

export interface ReportResponse {
  kind: "daily" | "weekly" | "monthly";
  start_date: string;
  end_date: string;
  date_label: string;
  language: Lang;
  summary: Summary;
  narrative: string;
  date?: string;
  month?: string;
}

export interface VoiceItemEntity {
  product_id: number;
  product_name: string;
  quantity: number;
  unit: string;
  unit_price: number | null;
  price_from_db?: boolean;
}

export interface VoiceExpenseEntity {
  category: string;
  amount: number;
}

export interface VoicePaymentEntity {
  method: string;
  amount: number;
}

export interface VoiceEntities {
  intent: Intent;
  amount: number | null;
  customer_id: number | null;
  customer_name: string | null;
  new_customer: boolean;
  product_id: number | null;
  product_name: string | null;
  new_product: boolean;
  quantity: number | null;
  unit: string | null;
  items: VoiceItemEntity[];
  expenses: VoiceExpenseEntity[];
  payments: VoicePaymentEntity[];
  payment_status: PaymentStatus | null;
  payment_method: string | null;
  category: string | null;
  categories: string[];
  purchase_price: number | null;
  selling_price: number | null;
  period: string | null;
  report_kind: string | null;
  date: string | null;
  total: number | null;
}

export interface VoiceResponse {
  understood: boolean;
  intent: Intent;
  confidence: number;
  needs_confirmation: boolean;
  executed: boolean;
  auto_saved: boolean;
  duplicate: boolean;
  message: string;
  spoken: string;
  clarification: string | null;
  missing: string[];
  entities: VoiceEntities;
  details: Record<string, unknown>;
  log_id: number | null;
  error: string | null;
}

export interface VoiceHistoryItem {
  id: number;
  transcript: string;
  language: Lang;
  intent: Intent;
  status: string;
  understood: boolean;
  response_text: string | null;
  created_at: string;
}

export type HistoryType =
  | "sale"
  | "credit"
  | "repayment"
  | "stock_purchase"
  | "stock_adjustment"
  | "expense";

export interface HistoryItem {
  key: string;
  type: HistoryType;
  date: string;
  created_at: string;
  title: string;
  subtitle: string;
  amount: number | null;
  paid: number | null;
  credit: number | null;
  direction: "in" | "out" | "neutral";
  source: string;
  status: string;
  customer_id: number | null;
  customer_name: string | null;
  product_id: number | null;
  product_name: string | null;
  quantity: number | null;
  unit: string | null;
  payment_status: PaymentStatus | null;
  payment_method: string | null;
  ref_id: number;
  sale_id: number | null;
}

export interface HistoryResponse {
  items: HistoryItem[];
  count: number;
  total: number;
  totals: {
    sales: number;
    expenses: number;
    credit_given: number;
    repayments: number;
    stock_purchases: number;
  };
  range: {
    start: string | null;
    end: string | null;
    period: string | null;
  };
}

export interface Settings {
  shop_name: string;
  owner_name: string;
  language: Lang;
  currency: string;
  demo_data_present: boolean;
  has_data: boolean;
  counts: {
    products: number;
    customers: number;
    sales: number;
    expenses: number;
    credit_entries: number;
    voice_commands: number;
  };
}
