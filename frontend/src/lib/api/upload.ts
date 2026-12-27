import { API_URL } from "./base";
import { ApiError, errorFromBody, unreachable } from "./errors";
import type { IngestResult } from "./schema";

interface UploadOptions {
  onProgress: (fraction: number) => void;
  signal: AbortSignal;
}

export class UploadCancelled extends Error {
  constructor() {
    super("Upload cancelled.");
    this.name = "UploadCancelled";
  }
}

/** XMLHttpRequest, because fetch cannot report how much of an upload has been sent. */
export function uploadHealthExport(file: File, { onProgress, signal }: UploadOptions): Promise<IngestResult> {
  return new Promise((resolve, reject) => {
    const call = new XMLHttpRequest();
    call.open("POST", `${API_URL}/api/ingest/xml`);
    call.responseType = "json";
    call.upload.onprogress = ({ loaded, total, lengthComputable }) => {
      if (lengthComputable && total > 0) onProgress(loaded / total);
    };
    call.onerror = () => reject(unreachable());
    call.onabort = () => reject(new UploadCancelled());
    call.onload = () => {
      const isOk = call.status >= 200 && call.status < 300;
      const data = (call.response as { data?: IngestResult } | null)?.data;
      if (isOk && data) resolve(data);
      else if (isOk) reject(new ApiError("bad_response", "The API answered with something this app cannot read.", call.status));
      else reject(errorFromBody(call.status, call.response));
    };
    signal.addEventListener("abort", () => call.abort(), { once: true });

    const body = new FormData();
    body.append("file", file);
    call.send(body);
  });
}
