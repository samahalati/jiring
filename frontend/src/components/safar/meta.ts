import type { IconName } from "@/components/ui/Icon";

export const TRIP_KINDS = [
  { id: "shomal", label: "شمال", icon: "stay" },
  { id: "kavir", label: "کویر", icon: "fun" },
  { id: "kuh", label: "کوه", icon: "trip" },
  { id: "shahr", label: "شهر", icon: "map" },
  { id: "other", label: "دیگر", icon: "other" },
] as const satisfies readonly { id: string; label: string; icon: IconName }[];

export const TRIP_STATUS = [
  { id: "planning", label: "در حال برنامه‌ریزی" },
  { id: "booked", label: "رزرو شده" },
  { id: "done", label: "انجام شد" },
  { id: "cancelled", label: "لغو شد" },
] as const;

export const ITEM_KINDS = [
  { id: "sight", label: "دیدنی", icon: "map" },
  { id: "food", label: "غذا", icon: "food" },
  { id: "stay", label: "اقامت", icon: "stay" },
  { id: "move", label: "مسیر", icon: "transport" },
  { id: "fun", label: "تفریح", icon: "fun" },
] as const satisfies readonly { id: string; label: string; icon: IconName }[];

export const RES_KINDS = [
  { id: "hotel", label: "هتل / ویلا", icon: "stay" },
  { id: "flight", label: "پرواز", icon: "trip" },
  { id: "train", label: "قطار", icon: "transport" },
  { id: "bus", label: "اتوبوس", icon: "transport" },
  { id: "car", label: "ماشین", icon: "transport" },
  { id: "other", label: "دیگر", icon: "ticket" },
] as const satisfies readonly { id: string; label: string; icon: IconName }[];

export const find = <T extends { id: string }>(list: readonly T[], id?: string | null): T => list.find((x) => x.id === id) ?? list[list.length - 1]!;

type Spot = { lat?: number | null; lng?: number | null; place?: string; title: string };

/** Web link (OpenStreetMap: no key, no tracking). */
export const mapLink = (i: Spot) =>
  i.lat != null && i.lng != null
    ? `https://www.openstreetmap.org/?mlat=${i.lat}&mlon=${i.lng}#map=15/${i.lat}/${i.lng}`
    : `https://www.openstreetmap.org/search?query=${encodeURIComponent(i.place || i.title)}`;

/** RFC 5870 `geo:` URI: the phone opens whatever maps app the user chose as default (Neshan, Balad,
 * Google Maps...), so we don't hard-code any vendor's private URL scheme. Only with coordinates. */
export const geoLink = (i: Spot) =>
  i.lat != null && i.lng != null ? `geo:${i.lat},${i.lng}?q=${i.lat},${i.lng}(${encodeURIComponent((i.place || i.title).replace(/[()]/g, " "))})` : null;

export const chip =
  "flex items-center gap-1.5 rounded-full border border-white/70 bg-white/60 px-3.5 py-2 text-sm transition active:scale-95 aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white";
