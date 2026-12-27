export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly hints: readonly string[];

  constructor(code: string, message: string, status: number, hints: readonly string[] = []) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.hints = hints;
  }
}

export const UNREACHABLE = "unreachable";

export function unreachable(): ApiError {
  return new ApiError(UNREACHABLE, "The API is not answering.", 0);
}

export function isUnreachable(error: unknown): boolean {
  return error instanceof ApiError && error.code === UNREACHABLE;
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Reload the page and try again.";
}

export function errorHints(error: unknown): readonly string[] {
  return error instanceof ApiError ? error.hints : [];
}

interface ErrorBody {
  error?: { code?: unknown; message?: unknown; hints?: unknown } | null;
}

/** Turns any failed response into an ApiError, including ones that are not our envelope. */
export function errorFromBody(status: number, body: unknown): ApiError {
  const error = (body as ErrorBody | null)?.error;
  if (error && typeof error.code === "string" && typeof error.message === "string") {
    const hints = Array.isArray(error.hints) ? error.hints.filter((hint) => typeof hint === "string") : [];
    return new ApiError(error.code, error.message, status, hints);
  }
  return new ApiError("bad_response", `The API answered with an unexpected response (${status}).`, status);
}
