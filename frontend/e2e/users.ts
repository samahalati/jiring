/** Demo identities created by `manage.py seed_demo`. */
export const USERS = {
  owner: { phone: "09120000001", name: "علی" },
  admin: { phone: "09120000002", name: "سارا" },
  member: { phone: "09120000003", name: "رضا" },
  viewer: { phone: "09120000004", name: "مریم" },
} as const;
export const CODE = process.env.OTP_FIXED_CODE ?? "123456";
export const stateFile = (role: keyof typeof USERS) => `e2e/.auth/${role}.json`;
export const toFa = (s: string) => s.replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[+d]!);
