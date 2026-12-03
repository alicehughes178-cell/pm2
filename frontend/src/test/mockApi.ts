import type { BoardData } from "@/lib/kanban";

export const json = (status: number, body: unknown = {}) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));

type Handler = (body: unknown) => Promise<Response>;

/**
 * Replaces fetch with a fake. `handlers` is keyed by "METHOD /url", for
 * example "GET /api/board". An unexpected request fails the test.
 */
export const mockApi = (handlers: Record<string, Handler>) => {
  const calls: { key: string; body: unknown }[] = [];

  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      const key = `${init?.method ?? "GET"} ${url}`;
      const handler = handlers[key];
      if (!handler) {
        throw new Error(`Unexpected request: ${key}`);
      }
      const body = init?.body ? JSON.parse(init.body as string) : undefined;
      calls.push({ key, body });
      return handler(body);
    })
  );

  return {
    calls,
    puts: () =>
      calls.filter((call) => call.key === "PUT /api/board").map((call) => call.body as BoardData),
  };
};
