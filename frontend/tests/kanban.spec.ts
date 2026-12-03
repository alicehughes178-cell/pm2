import { expect, test, type Locator, type Page } from "@playwright/test";
import { columns, removeButton, savedBoard, signInWithKnownBoard } from "./helpers";

// Tall enough that every card is on screen, so the mouse can drag it
test.use({ viewport: { width: 1400, height: 1100 } });

test.beforeEach(async ({ page }) => {
  await signInWithKnownBoard(page);
});

const drag = async (page: Page, from: Locator, to: Locator, toY?: number) => {
  const fromBox = await from.boundingBox();
  const toBox = await to.boundingBox();
  if (!fromBox || !toBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }
  await page.mouse.move(fromBox.x + fromBox.width / 2, fromBox.y + fromBox.height / 2);
  await page.mouse.down();
  await page.mouse.move(toBox.x + toBox.width / 2, toY ?? toBox.y + toBox.height / 2, {
    steps: 12,
  });
  await page.mouse.up();
};

const cardIdsInColumn = async (page: Page, columnId: string) =>
  (await savedBoard(page)).columns.find((c: { id: string }) => c.id === columnId).cardIds;

test("shows the board from the server", async ({ page }) => {
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
  await expect(columns(page)).toHaveCount(5);
  await expect(columns(page).nth(0).getByLabel("Column title")).toHaveValue("Backlog");
  await expect(columns(page).nth(4).getByLabel("Column title")).toHaveValue("Done");
  await expect(page.getByText("Align roadmap themes")).toBeVisible();
});

test("adds a card and keeps it after a reload", async ({ page }) => {
  const firstColumn = columns(page).first();
  await firstColumn.getByRole("button", { name: /add a card/i }).click();
  await firstColumn.getByPlaceholder("Card title").fill("Playwright card");
  await firstColumn.getByPlaceholder("Details").fill("Added via e2e.");
  await firstColumn.getByRole("button", { name: /add card/i }).click();
  await expect(firstColumn.getByText("Playwright card")).toBeVisible();

  await expect
    .poll(async () => JSON.stringify(await savedBoard(page)))
    .toContain("Playwright card");
  await page.reload();
  await expect(columns(page).first().getByText("Playwright card")).toBeVisible();
  await expect(columns(page).first().getByText("Added via e2e.")).toBeVisible();
});

test("edits a card and keeps the change after a reload", async ({ page }) => {
  const card = page.getByTestId("card-card-1");
  await card.getByRole("button", { name: /edit align roadmap themes/i }).click();
  await card.getByLabel("Card title").fill("Edited title");
  await card.getByLabel("Card details").fill("Edited details.");
  await card.getByRole("button", { name: "Save" }).click();
  await expect(card.getByText("Edited title")).toBeVisible();

  await expect
    .poll(async () => (await savedBoard(page)).cards["card-1"].title)
    .toBe("Edited title");
  await page.reload();
  await expect(page.getByTestId("card-card-1").getByText("Edited title")).toBeVisible();
  await expect(page.getByTestId("card-card-1").getByText("Edited details.")).toBeVisible();
});

test("removes a card and it stays gone after a reload", async ({ page }) => {
  await removeButton(page, "Align roadmap themes").click();
  await expect(page.getByText("Align roadmap themes")).toHaveCount(0);

  await expect.poll(async () => (await savedBoard(page)).cards["card-1"]).toBeUndefined();
  await page.reload();
  await expect(columns(page)).toHaveCount(5);
  await expect(page.getByText("Align roadmap themes")).toHaveCount(0);
  await expect(page.getByText("Gather customer signals")).toBeVisible();
});

test("renames a column, typing quickly, and keeps the whole name after a reload", async ({
  page,
}) => {
  const input = columns(page).first().getByLabel("Column title");
  await input.fill("");
  await input.pressSequentially("Ideas and other things to try", { delay: 5 });
  await expect(input).toHaveValue("Ideas and other things to try");

  await expect
    .poll(async () => (await savedBoard(page)).columns[0].title)
    .toBe("Ideas and other things to try");
  await page.reload();
  await expect(columns(page).first().getByLabel("Column title")).toHaveValue(
    "Ideas and other things to try"
  );
});

test("moves a card between columns and keeps it there after a reload", async ({ page }) => {
  const card = page.getByTestId("card-card-1");
  const target = page.getByTestId("column-col-review");
  await drag(page, card, target, (await target.boundingBox())!.y + 120);
  await expect(target.getByTestId("card-card-1")).toBeVisible();

  await expect.poll(() => cardIdsInColumn(page, "col-review")).toContain("card-1");
  await page.reload();
  await expect(page.getByTestId("column-col-review").getByTestId("card-card-1")).toBeVisible();
  await expect(page.getByTestId("column-col-backlog").getByTestId("card-card-1")).toHaveCount(0);
});

test("reorders cards within a column and keeps the order after a reload", async ({ page }) => {
  // Backlog starts as card-1, card-2; drop card-2 on top of card-1
  await drag(page, page.getByTestId("card-card-2"), page.getByTestId("card-card-1"));
  await expect.poll(() => cardIdsInColumn(page, "col-backlog")).toEqual(["card-2", "card-1"]);

  await page.reload();
  await expect(page.getByTestId("column-col-backlog").locator('[data-testid^="card-"]')).toContainText([
    "Gather customer signals",
    "Align roadmap themes",
  ]);
});

test("shows a message when saving fails and recovers on the next change", async ({ page }) => {
  await page.route("**/api/board", (route) =>
    route.request().method() === "PUT"
      ? route.fulfill({ status: 500, body: "{}" })
      : route.continue()
  );
  await removeButton(page, "Align roadmap themes").click();
  await expect(page.getByText(/could not be saved/i)).toBeVisible();
  await expect(page.getByText("Align roadmap themes")).toHaveCount(0);

  await page.unroute("**/api/board");
  await removeButton(page, "Gather customer signals").click();
  await expect(page.getByText(/could not be saved/i)).toHaveCount(0);

  // Both changes reach the server, because every save sends the whole board
  await expect.poll(async () => Object.keys((await savedBoard(page)).cards).length).toBe(6);
});

test("returns to sign in if the session ends while editing", async ({ page }) => {
  await page.request.post("/api/logout");
  await removeButton(page, "Align roadmap themes").click();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  await expect(columns(page)).toHaveCount(0);
});
