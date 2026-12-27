import { API_URL } from "./base";
import { ApiError, errorFromBody, unreachable } from "./errors";
import type { Meta, paths } from "./schema";

type Method = "get" | "post" | "put" | "delete";

type PathFor<M extends Method> = {
  [P in keyof paths]: paths[P] extends Record<M, object> ? P : never;
}[keyof paths];

type Operation<P extends keyof paths, M extends Method> = NonNullable<paths[P][M]>;
type Json<R> = R extends { content: { "application/json": infer Body } } ? Body : never;
type SuccessBody<Op> = Op extends { responses: infer R } ? Json<R[keyof R & (200 | 201)]> : never;

export type Data<P extends keyof paths, M extends Method> =
  SuccessBody<Operation<P, M>> extends { data: infer D } ? D : never;

type PathParams<Op> = Op extends { parameters: { path: infer V } } ? { params: V } : { params?: never };
type Query<Op> = Op extends { parameters: { query?: infer V } } ? { query?: V } : { query?: never };
type Body<Op> = Op extends { requestBody: { content: { "application/json": infer B } } }
  ? { body: B }
  : { body?: never };

type Options<P extends keyof paths, M extends Method> = PathParams<Operation<P, M>> &
  Query<Operation<P, M>> &
  Body<Operation<P, M>> & { signal?: AbortSignal };

export interface Result<D> {
  data: D;
  meta: Meta | null;
}

interface LooseOptions {
  params?: Record<string, string | number>;
  query?: Record<string, unknown>;
  body?: unknown;
  signal?: AbortSignal;
}

export function buildUrl(path: string, params: LooseOptions["params"], query: LooseOptions["query"]): string {
  const filled = path.replace(/\{(\w+)\}/g, (_, key: string) => {
    const value = params?.[key];
    if (value === undefined) throw new Error(`Missing path parameter: ${key}`);
    return encodeURIComponent(value);
  });
  const search = new URLSearchParams(
    Object.entries(query ?? {})
      .filter(([, value]) => value !== undefined && value !== null)
      .map(([key, value]) => [key, String(value)]),
  ).toString();
  return `${API_URL}${filled}${search ? `?${search}` : ""}`;
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

/** The one way to call the API. Unwraps the envelope, or throws an ApiError. */
export async function request<M extends Method, P extends PathFor<M>>(
  method: M,
  path: P,
  ...rest: Record<string, never> extends Options<P, M> ? [Options<P, M>?] : [Options<P, M>]
): Promise<Result<Data<P, M>>> {
  const { params, query, body, signal } = (rest[0] ?? {}) as LooseOptions;
  let response: Response;
  try {
    response = await fetch(buildUrl(path, params, query), {
      method: method.toUpperCase(),
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
      credentials: "omit",
      cache: "no-store",
    });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw unreachable();
  }

  const payload = await readJson(response);
  if (!response.ok) throw errorFromBody(response.status, payload);
  if (payload === null || typeof payload !== "object" || !("data" in payload)) {
    throw new ApiError("bad_response", "The API answered with something this app cannot read.", response.status);
  }
  return payload as Result<Data<P, M>>;
}
