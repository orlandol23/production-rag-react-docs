import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import summaries from "../src/traces/index.json" with { type: "json" };

for (const { id, question } of summaries) {
  test(`${id} fits the screen, is accessible and logs no error`, async ({ page }, testInfo) => {
    const errors: string[] = [];
    page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
    page.on("pageerror", (error) => errors.push(error.message));

    await page.goto(`/?q=${id}`);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(question);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    expect(errors).toEqual([]);
    await page.screenshot({ path: `screens/${testInfo.project.name}-${id}.png`, fullPage: true });
  });
}

test("is readable in under 3 seconds on a slow phone connection", async ({ page, context }) => {
  const session = await context.newCDPSession(page);
  // Chrome's "Slow 4G": 1.6 Mbit/s down, 150 ms of latency.
  await session.send("Network.emulateNetworkConditions", {
    offline: false, latency: 150, downloadThroughput: (1.6 * 1024 * 1024) / 8, uploadThroughput: (750 * 1024) / 8,
  });
  const started = Date.now();
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  expect(Date.now() - started).toBeLessThan(3000);
});

test("works from the keyboard", async ({ page, isMobile }) => {
  test.skip(isMobile || page.viewportSize()!.width < 1001, "the narrow layout uses a native select");
  await page.goto("/");
  await page.getByRole("link", { name: summaries[1]!.question }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(summaries[1]!.question);
  await page.goBack();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(summaries[0]!.question);
});
