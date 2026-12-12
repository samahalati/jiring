import createClient from "openapi-fetch";
import type { paths } from "./schema";


export class ApiError extends Error {
  constructor(
    message: string,
    readonly code: string,
    readonly status: number,
  ) {
    super(message);
  }
}

type Envelope = { error?: { code?: string; message?: string } };

/** Turn an openapi-fetch result into its data, or throw an `ApiError` with the server's Persian message. */
export function unwrap<T>(r: { data?: T; error?: unknown; response: Response }): T {
  if (r.error !== undefined || !r.response.ok) {
    const e = (r.error as Envelope | undefined)?.error;
    throw new ApiError(e?.message || "خطایی رخ داد؛ دوباره تلاش کنید", e?.code ?? "error", r.response.status);
  }
  return r.data as T;
}

export const OFFLINE_MESSAGE = "اینترنت وصل نیست؛ این کار فقط وقتی آنلاین هستی ممکن است";

/** A failed `fetch` (no network) becomes a readable ApiError instead of an English "Failed to fetch". */
export const api = createClient<paths>({
  baseUrl: "",
  fetch: async (req) => {
    try {
      return await fetch(req);
    } catch {
      throw new ApiError(OFFLINE_MESSAGE, "offline", 0);
    }
  },
});
