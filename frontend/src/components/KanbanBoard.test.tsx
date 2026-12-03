import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { KanbanBoard } from "@/components/KanbanBoard";
import { json, mockApi } from "@/test/mockApi";
import { testBoard } from "@/test/fixtures";

const getColumns = () => screen.getAllByTestId(/column-/i);
const findFirstColumn = async () => (await screen.findAllByTestId(/column-/i))[0];

const renderBoard = (overrides: Parameters<typeof mockApi>[0] = {}) => {
  const onLogout = vi.fn();
  const api = mockApi({
    "GET /api/board": () => json(200, testBoard),
    "PUT /api/board": () => json(200, testBoard),
    ...overrides,
  });
  render(<KanbanBoard onLogout={onLogout} />);
  return { api, onLogout };
};

const lastPut = (api: ReturnType<typeof mockApi>) => api.puts().at(-1)!;

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("loading", () => {
  it("shows a loading state, then the board from the API", async () => {
    renderBoard();
    expect(screen.getByText(/loading your board/i)).toBeInTheDocument();
    expect(await screen.findAllByTestId(/column-/i)).toHaveLength(5);
    expect(screen.getByText("Align roadmap themes")).toBeInTheDocument();
    expect(within(getColumns()[2]).getByLabelText("Column title")).toHaveValue("In Progress");
  });

  it("shows what the API returns, not built-in data", async () => {
    const custom = {
      columns: [{ id: "col-x", title: "Only column", cardIds: ["card-x"] }],
      cards: { "card-x": { id: "card-x", title: "Only card", details: "From the server" } },
    };
    renderBoard({ "GET /api/board": () => json(200, custom) });
    expect(await screen.findAllByTestId(/column-/i)).toHaveLength(1);
    expect(screen.getByText("Only card")).toBeInTheDocument();
    expect(screen.queryByText("Align roadmap themes")).not.toBeInTheDocument();
  });

  it("does not save just by loading", async () => {
    const { api } = renderBoard();
    await findFirstColumn();
    expect(api.puts()).toHaveLength(0);
  });

  it("shows an error when the board cannot be loaded", async () => {
    renderBoard({ "GET /api/board": () => json(500) });
    expect(await screen.findByText(/could not load your board/i)).toBeInTheDocument();
  });

  it("shows an error when the network fails", async () => {
    renderBoard({ "GET /api/board": () => Promise.reject(new Error("offline")) });
    expect(await screen.findByText(/could not load your board/i)).toBeInTheDocument();
  });

  it("returns to sign in when the session has expired", async () => {
    const { onLogout } = renderBoard({ "GET /api/board": () => json(401) });
    await waitFor(() => expect(onLogout).toHaveBeenCalled());
  });
});

describe("saving changes", () => {
  it("saves a renamed column", async () => {
    const { api } = renderBoard();
    const input = within(await findFirstColumn()).getByLabelText("Column title");
    await userEvent.clear(input);
    await userEvent.type(input, "New Name");

    expect(input).toHaveValue("New Name");
    await waitFor(() => expect(lastPut(api).columns[0].title).toBe("New Name"));
  });

  it("saves an added card in the right column", async () => {
    const { api } = renderBoard();
    const column = await findFirstColumn();
    await userEvent.click(within(column).getByRole("button", { name: /add a card/i }));
    await userEvent.type(within(column).getByPlaceholderText(/card title/i), "New card");
    await userEvent.type(within(column).getByPlaceholderText(/details/i), "Notes");
    await userEvent.click(within(column).getByRole("button", { name: /add card/i }));

    expect(within(column).getByText("New card")).toBeInTheDocument();
    await waitFor(() => expect(api.puts()).toHaveLength(1));
    const saved = lastPut(api);
    const newId = saved.columns[0].cardIds.at(-1)!;
    expect(saved.cards[newId]).toMatchObject({ title: "New card", details: "Notes" });
    expect(saved.columns[1].cardIds).toEqual(testBoard.columns[1].cardIds);
  });

  it("saves an edited card", async () => {
    const { api } = renderBoard();
    const column = await findFirstColumn();
    await userEvent.click(
      within(column).getByRole("button", { name: /edit align roadmap themes/i })
    );
    const title = within(column).getByLabelText("Card title");
    await userEvent.clear(title);
    await userEvent.type(title, "Renamed card");
    const details = within(column).getByLabelText("Card details");
    await userEvent.clear(details);
    await userEvent.type(details, "New details");
    await userEvent.click(within(column).getByRole("button", { name: "Save" }));

    expect(within(column).getByText("Renamed card")).toBeInTheDocument();
    await waitFor(() => expect(api.puts()).toHaveLength(1));
    expect(lastPut(api).cards["card-1"]).toEqual({
      id: "card-1",
      title: "Renamed card",
      details: "New details",
    });
  });

  it("does not save when an edit is cancelled", async () => {
    const { api } = renderBoard();
    const column = await findFirstColumn();
    await userEvent.click(
      within(column).getByRole("button", { name: /edit align roadmap themes/i })
    );
    await userEvent.type(within(column).getByLabelText("Card title"), " extra");
    await userEvent.click(within(column).getByRole("button", { name: "Cancel" }));

    expect(within(column).getByText("Align roadmap themes")).toBeInTheDocument();
    expect(api.puts()).toHaveLength(0);
  });

  it("does not save an edit with an empty title", async () => {
    const { api } = renderBoard();
    const column = await findFirstColumn();
    await userEvent.click(
      within(column).getByRole("button", { name: /edit align roadmap themes/i })
    );
    await userEvent.clear(within(column).getByLabelText("Card title"));
    await userEvent.click(within(column).getByRole("button", { name: "Save" }));

    expect(within(column).getByLabelText("Card title")).toBeInTheDocument();
    expect(api.puts()).toHaveLength(0);
  });

  it("saves a removed card", async () => {
    const { api } = renderBoard();
    const column = await findFirstColumn();
    await userEvent.click(
      within(column).getByRole("button", { name: /delete align roadmap themes/i })
    );

    expect(within(column).queryByText("Align roadmap themes")).not.toBeInTheDocument();
    await waitFor(() => expect(api.puts()).toHaveLength(1));
    const saved = lastPut(api);
    expect(saved.cards["card-1"]).toBeUndefined();
    expect(saved.columns[0].cardIds).toEqual(["card-2"]);
  });

  it("sends the whole board each time, in the shape the API expects", async () => {
    const { api } = renderBoard();
    const column = await findFirstColumn();
    await userEvent.click(
      within(column).getByRole("button", { name: /delete align roadmap themes/i })
    );
    await waitFor(() => expect(api.puts()).toHaveLength(1));

    const saved = lastPut(api);
    expect(saved.columns.map((c) => c.id)).toEqual(testBoard.columns.map((c) => c.id));
    expect(Object.keys(saved.cards)).toHaveLength(7);
  });
});

describe("save problems", () => {
  it("shows a message when a save fails, and clears it after a later save works", async () => {
    let attempt = 0;
    renderBoard({
      "PUT /api/board": () => (++attempt === 1 ? json(500) : json(200, testBoard)),
    });
    const column = await findFirstColumn();

    await userEvent.click(
      within(column).getByRole("button", { name: /delete align roadmap themes/i })
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not be saved/i);
    // The change is still shown, not rolled back
    expect(within(column).queryByText("Align roadmap themes")).not.toBeInTheDocument();

    await userEvent.click(
      within(column).getByRole("button", { name: /delete gather customer signals/i })
    );
    await waitFor(() => expect(screen.queryByRole("alert")).not.toBeInTheDocument());
  });

  it("shows a message when the network fails during a save", async () => {
    renderBoard({ "PUT /api/board": () => Promise.reject(new Error("offline")) });
    const column = await findFirstColumn();
    await userEvent.click(
      within(column).getByRole("button", { name: /delete align roadmap themes/i })
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not be saved/i);
  });

  it("returns to sign in when a save finds the session has expired", async () => {
    const { onLogout } = renderBoard({ "PUT /api/board": () => json(401) });
    const column = await findFirstColumn();
    await userEvent.click(
      within(column).getByRole("button", { name: /delete align roadmap themes/i })
    );
    await waitFor(() => expect(onLogout).toHaveBeenCalled());
  });

  it("sends one save at a time and finishes with the newest board", async () => {
    let releaseFirst: (response: Response) => void = () => {};
    let attempt = 0;
    const { api } = renderBoard({
      "PUT /api/board": () =>
        ++attempt === 1
          ? new Promise<Response>((resolve) => {
              releaseFirst = resolve;
            })
          : json(200, testBoard),
    });
    const input = within(await findFirstColumn()).getByLabelText("Column title");

    await userEvent.clear(input); // starts save 1, which stays in flight
    await userEvent.type(input, "Latest");

    expect(api.puts()).toHaveLength(1); // nothing else sent while it is in flight
    releaseFirst(new Response("{}", { status: 200 }));

    await waitFor(() => expect(api.puts()).toHaveLength(2));
    expect(lastPut(api).columns[0].title).toBe("Latest");
    expect(api.puts()[0].columns[0].title).toBe("");
  });
});

describe("display", () => {
  it("uses the singular label for a column with one card", async () => {
    renderBoard();
    await findFirstColumn();
    const [backlog, discovery] = getColumns();
    expect(within(backlog).getByText("2 cards")).toBeInTheDocument();
    expect(within(discovery).getByText("1 card")).toBeInTheDocument();
  });

  it("signs out through the header button", async () => {
    const { onLogout } = renderBoard();
    await findFirstColumn();
    await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(onLogout).toHaveBeenCalledTimes(1);
  });
});
