import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthGate } from "@/components/AuthGate";
import { testBoard } from "@/test/fixtures";

const reply = (status: number, body: unknown = {}) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));
const board = () => reply(200, testBoard);

const mockFetch = (handlers: Record<string, () => Promise<Response>>) => {
  const fetchMock = vi.fn((url: string) => {
    const handler = handlers[url];
    if (!handler) throw new Error(`Unexpected fetch: ${url}`);
    return handler();
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
};

const signIn = async (username: string, password: string) => {
  await userEvent.type(await screen.findByLabelText(/username/i), username);
  await userEvent.type(screen.getByLabelText(/password/i), password);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("AuthGate", () => {
  it("shows a loading state before the session check finishes", () => {
    mockFetch({ "/api/me": () => new Promise(() => {}) });
    render(<AuthGate />);
    expect(screen.getByText(/loading/i)).toBeInTheDocument();
  });

  it("shows the login form when not signed in", async () => {
    mockFetch({ "/api/me": () => reply(401) });
    render(<AuthGate />);
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByTestId(/column-/)).not.toBeInTheDocument();
  });

  it("shows the board when a session already exists", async () => {
    mockFetch({ "/api/me": () => reply(200), "/api/board": board });
    render(<AuthGate />);
    expect(await screen.findAllByTestId(/column-/)).toHaveLength(5);
    expect(screen.queryByRole("button", { name: "Sign in" })).not.toBeInTheDocument();
  });

  it("shows the login form if the session check fails", async () => {
    mockFetch({ "/api/me": () => Promise.reject(new Error("offline")) });
    render(<AuthGate />);
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
  });

  it("sends the credentials and shows the board on success", async () => {
    const fetchMock = mockFetch({
      "/api/me": () => reply(401),
      "/api/login": () => reply(200),
      "/api/board": board,
    });
    render(<AuthGate />);
    await signIn("user", "password");

    expect(await screen.findAllByTestId(/column-/)).toHaveLength(5);
    const loginCall = fetchMock.mock.calls.find(([url]) => url === "/api/login");
    const init = (loginCall as unknown as [string, RequestInit])[1];
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body as string)).toEqual({
      username: "user",
      password: "password",
    });
  });

  it("shows an error and stays on the form when credentials are wrong", async () => {
    mockFetch({
      "/api/me": () => reply(401),
      "/api/login": () => reply(401),
    });
    render(<AuthGate />);
    await signIn("user", "wrong");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid username or password"
    );
    expect(screen.queryByTestId(/column-/)).not.toBeInTheDocument();
  });

  it("signs out and returns to the login form", async () => {
    const fetchMock = mockFetch({
      "/api/me": () => reply(200),
      "/api/board": board,
      "/api/logout": () => reply(200),
    });
    render(<AuthGate />);
    await userEvent.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByTestId(/column-/)).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("/api/logout", { method: "POST" });
  });
});
