import { expect, type Page } from "@playwright/test";
import { testBoard } from "../src/test/fixtures";

export const columns = (page: Page) => page.locator('[data-testid^="column-"]');

// Signs in through the form, like a user would.
export const login = async (page: Page) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
  await expect(columns(page)).toHaveCount(5);
};

// Signs in through the API and resets the board to a known state (fixed ids),
// so every test starts from the same place whatever earlier tests did.
export const signInWithKnownBoard = async (page: Page) => {
  const loginResponse = await page.request.post("/api/login", {
    data: { username: "user", password: "password" },
  });
  expect(loginResponse.ok()).toBeTruthy();
  const reset = await page.request.put("/api/board", { data: testBoard });
  expect(reset.ok()).toBeTruthy();
  await page.goto("/");
  await expect(columns(page)).toHaveCount(5);
};

// The board as the server has it stored right now.
export const savedBoard = async (page: Page) => {
  const response = await page.request.get("/api/board");
  return response.json();
};

// The remove button of a card, by the card's title. The card itself also has
// role="button" and its name contains this text, so the name must match exactly.
export const removeButton = (page: Page, cardTitle: string) =>
  page.getByRole("button", { name: `Delete ${cardTitle}`, exact: true });
