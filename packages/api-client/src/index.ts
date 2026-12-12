import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type * from "./schema";
export type ApiError = components["schemas"]["ErrorEnvelope"];

const LOOPBACK_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]"]);

function assertSecureBaseUrl(baseUrl: string): void {
  let url: URL;
  try {
    url = new URL(baseUrl);
  } catch {
    throw new Error("createApiClient: baseUrl must be an absolute URL.");
  }
  const isLoopback = LOOPBACK_HOSTS.has(url.hostname);
  if (url.protocol !== "https:" && !(url.protocol === "http:" && isLoopback)) {
    throw new Error(
      "createApiClient: baseUrl must use https (http is allowed only for localhost/127.0.0.1).",
    );
  }
}

export function createApiClient(
  baseUrl: string,
  getAccessToken: () => Promise<string | null>,
) {
  assertSecureBaseUrl(baseUrl);
  const client = createClient<paths>({ baseUrl });
  client.use({
    async onRequest({ request }) {
      const token = await getAccessToken();
      if (token) {
        request.headers.set("Authorization", `Bearer ${token}`);
      }
      if (!request.headers.has("X-Request-ID")) {
        request.headers.set("X-Request-ID", crypto.randomUUID());
      }
      return request;
    },
  });
  return client;
}

/** Upload or replace a Brand Kit logo, sending the file as multipart/form-data. */
export function putBrandKitLogo(
  client: ReturnType<typeof createApiClient>,
  brandKitId: string,
  logoKind: components["schemas"]["LogoKind"],
  file: File,
) {
  return client.PUT("/api/v1/brand-kits/{brand_kit_id}/logos/{logo_kind}", {
    params: { path: { brand_kit_id: brandKitId, logo_kind: logoKind } },
    // The generated body type models the file as a string; the serializer sends the real File.
    body: { file: "" },
    bodySerializer: () => {
      const form = new FormData();
      form.append("file", file);
      return form;
    },
  });
}
