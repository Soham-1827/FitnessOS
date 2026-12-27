/** Inlined at build time. The browser calls the API directly; there is no Next.js proxy or rewrite. */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

export const API_ORIGIN = new URL(API_URL).origin;
