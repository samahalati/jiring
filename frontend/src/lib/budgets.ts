import type { BudgetRow } from "./api/hooks";
import { MONTHS } from "./jdate";
import { faNum, formatToman } from "./money";

/** "85٪ · ۸۵۰٬۰۰۰ از ۱٬۰۰۰٬۰۰۰ تومان", or the overrun once the limit is gone. */
export const budgetLine = (r: Pick<BudgetRow, "state" | "percent" | "spent" | "limit">) =>
  r.state === "over"
    ? `از سقف گذشته: ${formatToman(r.spent)} از ${formatToman(r.limit)}`
    : `${faNum(r.percent)}٪ · ${formatToman(r.spent)} از ${formatToman(r.limit)}`;

/** "1405-01" -> "فروردین ۱۴۰۵" */
export const periodLabel = (period: string) => {
  const [year, month] = period.split("-").map(Number) as [number, number];
  return `${MONTHS[month - 1]} ${faNum(year).replace(/٬/g, "")}`;
};
