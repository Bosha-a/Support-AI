import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type * from "./schema";
export type ApiError = components["schemas"]["ErrorEnvelope"];

export function createApiClient(
  baseUrl: string,
  getAccessToken: () => Promise<string | null>,
) {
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
