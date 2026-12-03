import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { KanbanBoard } from "@/components/KanbanBoard";
import { json, mockApi } from "@/test/mockApi";
import { testBoard } from "@/test/fixtures";

const renamed = {
  ...testBoard,
  columns: testBoard.columns.map((column, index) =>
    index === 0 ? { ...column, title: "Ideas" } : column
  ),
};

const renderBoard = (overrides: Parameters<typeof mockApi>[0] = {}) => {
  const onLogout = vi.fn();
  const api = mockApi({
    "GET /api/board": () => json(200, testBoard),
    "PUT /api/board": () => json(200, testBoard),
    "POST /api/chat": () => json(200, { reply: "Hello there", board: testBoard }),
    ...overrides,
  });
  render(<KanbanBoard onLogout={onLogout} />);
  return { api, onLogout };
};

const ask = async (message: string) => {
  const user = userEvent.setup();
  await screen.findAllByTestId(/column-/i);
  await user.type(screen.getByLabelText("Message"), message);
  await user.click(screen.getByRole("button", { name: "Send" }));
  return user;
};

const chats = (api: ReturnType<typeof mockApi>) =>
  api.calls.filter((call) => call.key === "POST /api/chat").map((call) => call.body as any);

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("chat sidebar", () => {
  it("shows the sent message and the reply", async () => {
    renderBoard();
    await ask("Hi AI");
    expect(screen.getByText("Hi AI")).toBeInTheDocument();
    expect(await screen.findByText("Hello there")).toBeInTheDocument();
    expect(screen.getByLabelText("Message")).toHaveValue("");
  });

  it("shows a loading indicator while waiting, and stops Send being used twice", async () => {
    let finish: (value: Response) => void = () => {};
    renderBoard({
      "POST /api/chat": () => new Promise<Response>((resolve) => (finish = resolve)),
    });
    await ask("Slow one");
    expect(screen.getByText(/thinking/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();

    finish(new Response(JSON.stringify({ reply: "Done", board: testBoard }), { status: 200 }));
    expect(await screen.findByText("Done")).toBeInTheDocument();
    expect(screen.queryByText(/thinking/i)).not.toBeInTheDocument();
  });

  it("does not send an empty message", async () => {
    const { api } = renderBoard();
    await screen.findAllByTestId(/column-/i);
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    expect(chats(api)).toHaveLength(0);
  });

  it("sends the earlier conversation with each new message", async () => {
    const { api } = renderBoard();
    const user = await ask("First");
    await screen.findByText("Hello there");
    await user.type(screen.getByLabelText("Message"), "Second");
    await user.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(chats(api)).toHaveLength(2));

    expect(chats(api)[0]).toEqual({ message: "First", history: [] });
    expect(chats(api)[1]).toEqual({
      message: "Second",
      history: [
        { role: "user", content: "First" },
        { role: "assistant", content: "Hello there" },
      ],
    });
  });

  it("shows the server's message when the AI fails", async () => {
    renderBoard({ "POST /api/chat": () => json(503, { detail: "OPENAI_API_KEY is not set." }) });
    await ask("Hi");
    expect(await screen.findByText("OPENAI_API_KEY is not set.")).toBeInTheDocument();
    expect(screen.getByText("Hi")).toBeInTheDocument(); // the question stays on screen
  });

  it("shows a general message when the server gives no detail", async () => {
    renderBoard({ "POST /api/chat": () => json(500) });
    await ask("Hi");
    expect(await screen.findByText(/could not answer/i)).toBeInTheDocument();
  });

  it("shows an error when the network fails, and the next message works", async () => {
    let fail = true;
    renderBoard({
      "POST /api/chat": () =>
        fail ? Promise.reject(new Error("offline")) : json(200, { reply: "Back", board: testBoard }),
    });
    const user = await ask("One");
    expect(await screen.findByText("offline")).toBeInTheDocument();

    fail = false;
    await user.type(screen.getByLabelText("Message"), "Two");
    await user.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("Back")).toBeInTheDocument();
    expect(screen.queryByText("offline")).not.toBeInTheDocument();
  });

  it("returns to sign in when the session has ended", async () => {
    const { onLogout } = renderBoard({ "POST /api/chat": () => json(401) });
    await ask("Hi");
    await waitFor(() => expect(onLogout).toHaveBeenCalled());
  });
});

describe("board changes from the chat", () => {
  it("shows the board in the reply without a reload and without saving it again", async () => {
    const { api } = renderBoard({
      "POST /api/chat": () => json(200, { reply: "Renamed it.", board: renamed }),
    });
    await ask("Rename Backlog to Ideas");
    await screen.findByText("Renamed it.");

    await waitFor(() =>
      expect(screen.getAllByLabelText("Column title")[0]).toHaveValue("Ideas")
    );
    expect(api.puts()).toHaveLength(0); // the server already saved it
  });

  it("later edits build on the board the chat returned", async () => {
    const { api } = renderBoard({
      "POST /api/chat": () => json(200, { reply: "Renamed it.", board: renamed }),
    });
    const user = await ask("Rename");
    await screen.findByText("Renamed it.");

    await user.type(screen.getAllByLabelText("Column title")[1], "!");
    await waitFor(() => expect(api.puts().length).toBeGreaterThan(0));
    const saved = api.puts().at(-1)!;
    expect(saved.columns[0].title).toBe("Ideas");
    expect(saved.columns[1].title.endsWith("!")).toBe(true);
  });

  it("leaves the board alone when the AI fails", async () => {
    renderBoard({ "POST /api/chat": () => json(502, { detail: "The AI could not answer." }) });
    await ask("Hi");
    await screen.findByText("The AI could not answer.");
    expect(screen.getAllByLabelText("Column title")[0]).toHaveValue("Backlog");
  });
});

describe("collapsing the sidebar", () => {
  it("can be hidden and opened again", async () => {
    renderBoard();
    const user = userEvent.setup();
    await screen.findAllByTestId(/column-/i);

    expect(screen.getByLabelText("AI chat")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Open chat" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Hide chat" }));
    expect(screen.getByLabelText("AI chat", { selector: "aside" })).not.toBeVisible();

    await user.click(screen.getByRole("button", { name: "Open chat" }));
    expect(screen.getByLabelText("AI chat")).toBeVisible();
  });

  it("keeps the conversation while hidden", async () => {
    renderBoard();
    const user = await ask("Remember me");
    await screen.findByText("Hello there");
    await user.click(screen.getByRole("button", { name: "Hide chat" }));
    await user.click(screen.getByRole("button", { name: "Open chat" }));
    expect(screen.getByText("Remember me")).toBeVisible();
    expect(screen.getByText("Hello there")).toBeVisible();
  });
});
