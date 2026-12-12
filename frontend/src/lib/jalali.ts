const fmt = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { year: "numeric", month: "long", day: "numeric" });
const short = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { month: "short", day: "numeric" });

export const jalali = (iso: string): string => fmt.format(new Date(iso));
export const jalaliShort = (iso: string): string => short.format(new Date(iso));
export const todayIso = (): string => new Date().toISOString().slice(0, 10);
