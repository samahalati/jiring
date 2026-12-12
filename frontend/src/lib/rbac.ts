import type { Member } from "@/lib/api/hooks";

export type Role = NonNullable<Member["role"]>;
/** Mirrors backend `circles.permissions`: the server is the authority, this only hides buttons. */
const RANK: Record<string, number> = { viewer: 0, member: 1, admin: 2, owner: 3 };
export const ROLE_LABEL: Record<string, string> = { owner: "مدیر اصلی", admin: "مدیر", member: "عضو", viewer: "ناظر" };
export const can = (role: string | undefined, atLeast: Role) => (RANK[role ?? "viewer"] ?? 0) >= (RANK[atLeast] ?? 9);
