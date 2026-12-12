const P = {
  food: "M7 3v8M4 3v5a3 3 0 0 0 6 0V3M7 11v10M17 3c-2 1.5-3 4-3 7 0 2 1 3 3 3V3Zm0 10v8",
  transport: "M5 16V11l2-5h10l2 5v5M3 16h18M7 19.5v-3M17 19.5v-3M8 12h.01M16 12h.01",
  stay: "M3 19V6M3 13h18v6M21 13a3 3 0 0 0-3-3h-7v3M7 10.5h.01",
  shopping: "M5 8h14l-1 12H6L5 8ZM9 8a3 3 0 0 1 6 0",
  bills: "M6 3h12v18l-3-2-3 2-3-2-3 2V3ZM9 8h6M9 12h6",
  fun: "M12 3l2.4 5.6L20 10l-4.2 3.8L17 20l-5-3-5 3 1.2-6.2L4 10l5.6-1.4L12 3Z",
  other: "M5 12h.01M12 12h.01M19 12h.01",
  plus: "M12 5v14M5 12h14",
  pot: "M4 11h16v6a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-6ZM2 11h20M9 7c0-1.5 1-1.5 1-3M14 7c0-1.5 1-1.5 1-3",
  edit: "M4 20h4L19 9l-4-4L4 16v4ZM13.5 6.5l4 4",
  bell: "M6 16V11a6 6 0 1 1 12 0v5l1.5 2h-15L6 16ZM10 20.5a2 2 0 0 0 4 0",
  check: "M5 12.5l4.5 4.5L19 7.5",
  x: "M6 6l12 12M18 6L6 18",
  link: "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1",
  users: "M16 20v-1.5a3.5 3.5 0 0 0-3.5-3.5h-5A3.5 3.5 0 0 0 4 18.5V20M10 12a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM20 20v-1.5a3.5 3.5 0 0 0-2.5-3.3M15.5 5.2a3.5 3.5 0 0 1 0 6.6",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  wallet: "M4 7h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4V7Zm0 0V6a2 2 0 0 1 2-2h10M16 14h.01",
  back: "M9 5l7 7-7 7",
  logout: "M10 4H5v16h5M15 8l4 4-4 4M19 12H9",
  download: "M12 4v11M7 11l5 5 5-5M5 20h14",
  trash: "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13",
  swap: "M7 7h13l-3-3M17 17H4l3 3",
  card: "M3 7h18v10H3V7Zm0 3h18M7 14h3",
  map: "M12 21s7-6.2 7-11a7 7 0 1 0-14 0c0 4.8 7 11 7 11ZM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z",
  trip: "M3 12l18-8-7 17-2.5-7L3 12Z",
  bag: "M7 8V6a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v2M5 8h14a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1ZM4 13h16",
  vote: "M5 13l4 4L19 7M5 5h6M5 9h3",
  ticket: "M4 8a2 2 0 0 0 0 4v4h16v-4a2 2 0 0 1 0-4V6H4v2ZM14 6v12",
  calendar: "M5 6h14a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1ZM4 10h16M8 3v4M16 3v4",
  coins: "M12 8c4 0 7-1.3 7-3s-3-3-7-3-7 1.3-7 3 3 3 7 3Zm-7 0v4c0 1.7 3 3 7 3s7-1.3 7-3V8M5 12v4c0 1.7 3 3 7 3s7-1.3 7-3v-4",
} as const;

export type IconName = keyof typeof P;

export const Icon = ({ name, size = 20, className = "" }: { name: IconName; size?: number; className?: string }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden className={className}>
    <path d={P[name]} />
  </svg>
);

export const CATEGORIES: { id: string; label: string; icon: IconName }[] = [
  { id: "food", label: "خوراک", icon: "food" },
  { id: "transport", label: "رفت‌وآمد", icon: "transport" },
  { id: "stay", label: "اقامت", icon: "stay" },
  { id: "shopping", label: "خرید", icon: "shopping" },
  { id: "bills", label: "قبوض", icon: "bills" },
  { id: "fun", label: "تفریح", icon: "fun" },
  { id: "other", label: "سایر", icon: "other" },
];
export const categoryOf = (id: string) => CATEGORIES.find((c) => c.id === id) ?? CATEGORIES[CATEGORIES.length - 1]!;
