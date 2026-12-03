import { expect, test, type Page } from "@playwright/test";
import { testBoard } from "../src/test/fixtures";
import { columns, savedBoard, signInWithKnownBoard } from "./helpers";

test.use({ viewport: { width: 1400, height: 1100 } });

test.beforeEach(async ({ page }) => {
  await signInWithKnownBoard(page);
});

const send = async (page: Page, message: string) => {
  await page.getByLabel("Message").fill(message);
  await page.getByRole("button", { name: "Send" }).click();
};

// Stands in for the AI only: the board change is saved through the real API, as the
// real endpoint would, so the page and the stored board agree afterwards.
const mockChat = async (page: Page, reply: string, change?: (board: typeof testBoard) => typeof testBoard) => {
  const requests: { message: string; history: unknown[] }[] = [];
  await page.route("**/api/chat", async (route) => {
    requests.push(route.request().postDataJSON());
    const board = change ? change(structuredClone(await savedBoard(page))) : await savedBoard(page);
    if (change) {
      await page.request.put("/api/board", { data: board });
    }
    await route.fulfill({ json: { reply, board } });
  });
  return requests;
};

test("a chat message gets a reply and the AI's change appears and persists", async ({ page }) => {
  const requests = await mockChat(page, "I renamed Backlog to Ideas.", (board) => {
    board.columns[0].title = "Ideas";
    return board;
  });

  await send(page, "Rename Backlog to Ideas");

  await expect(page.getByText("Rename Backlog to Ideas")).toBeVisible();
  await expect(page.getByText("I renamed Backlog to Ideas.")).toBeVisible();
  await expect(columns(page).first().getByLabel("Column title")).toHaveValue("Ideas");
  expect(requests).toEqual([{ message: "Rename Backlog to Ideas", history: [] }]);

  await page.reload();
  await expect(columns(page)).toHaveCount(5);
  await expect(columns(page).first().getByLabel("Column title")).toHaveValue("Ideas");
});

test("an AI-created card shows straight away and survives a reload", async ({ page }) => {
  await mockChat(page, "Added it.", (board) => {
    board.cards["card-ai"] = { id: "card-ai", title: "Card from the AI", details: "Made by chat" };
    board.columns[1].cardIds.push("card-ai");
    return board;
  });

  await send(page, "Add a card");
  await expect(columns(page).nth(1).getByText("Card from the AI")).toBeVisible();

  await page.reload();
  await expect(columns(page).nth(1).getByText("Card from the AI")).toBeVisible();
});

test("the second message carries the first exchange", async ({ page }) => {
  const requests = await mockChat(page, "Noted.");
  await send(page, "First");
  await expect(page.getByText("Noted.")).toBeVisible();
  await send(page, "Second");
  await expect(page.getByText("Noted.")).toHaveCount(2);

  expect(requests[1]).toEqual({
    message: "Second",
    history: [
      { role: "user", content: "First" },
      { role: "assistant", content: "Noted." },
    ],
  });
});

test("a failed AI call shows an error and leaves the board alone", async ({ page }) => {
  await page.route("**/api/chat", (route) =>
    route.fulfill({ status: 502, json: { detail: "The AI could not answer. Please try again." } })
  );
  await send(page, "Hello");
  await expect(page.getByText("The AI could not answer. Please try again.")).toBeVisible();
  expect(await savedBoard(page)).toEqual(testBoard);
});

test("the sidebar can be hidden and shown again, keeping the conversation", async ({ page }) => {
  await mockChat(page, "Hello back.");
  await send(page, "Hello");
  await expect(page.getByText("Hello back.")).toBeVisible();

  await page.getByRole("button", { name: "Hide chat" }).click();
  await expect(page.getByLabel("Message")).toBeHidden();
  await expect(columns(page)).toHaveCount(5);

  await page.getByRole("button", { name: "Open chat" }).click();
  await expect(page.getByLabel("Message")).toBeVisible();
  await expect(page.getByText("Hello back.")).toBeVisible();
});

test("the board is not covered by the sidebar on a wide screen", async ({ page }) => {
  const lastColumn = await columns(page).last().boundingBox();
  const sidebar = await page.getByLabel("AI chat").boundingBox();
  expect(lastColumn && sidebar && lastColumn.x + lastColumn.width <= sidebar.x).toBeTruthy();
});

test.describe("on a narrow screen", () => {
  test.use({ viewport: { width: 480, height: 800 } });

  test("the chat starts hidden so the board is usable, and opens on request", async ({ page }) => {
    await expect(page.getByLabel("Message")).toBeHidden();
    await expect(page.getByRole("button", { name: "Open chat" })).toBeVisible();

    await page.getByRole("button", { name: "Open chat" }).click();
    await expect(page.getByLabel("Message")).toBeVisible();
  });
});
