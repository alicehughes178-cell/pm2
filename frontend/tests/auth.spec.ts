import { expect, test } from "@playwright/test";
import { login, removeButton, savedBoard, signInWithKnownBoard } from "./helpers";

test("shows the login form and no board when not signed in", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(0);
});

test("rejects wrong credentials", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("wrong");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Invalid username or password")).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(0);
});

test("signs in with the correct credentials", async ({ page }) => {
  await login(page);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
});

test("keeps the session across a reload", async ({ page }) => {
  await login(page);
  await page.reload();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(5);
});

test("signs out and then needs to sign in again", async ({ page }) => {
  await login(page);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(0);
});

test("board changes survive signing out and back in", async ({ page }) => {
  await signInWithKnownBoard(page);
  await removeButton(page, "Align roadmap themes").click();
  await expect(page.getByText("Align roadmap themes")).toHaveCount(0);
  await expect.poll(async () => (await savedBoard(page)).cards["card-1"]).toBeUndefined();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();

  await login(page);
  await expect(page.getByText("Align roadmap themes")).toHaveCount(0);
  await expect(page.getByText("Gather customer signals")).toBeVisible();
});
