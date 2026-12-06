import { test, expect } from "@playwright/test";

test.describe("KassaNazorat Web E2E", () => {
  test("ariza yuborish, tasdiqlash, ROI va mavzu/til almashtirish", async ({ page }) => {
    await page.goto("http://127.0.0.1:8000/");

    // Til va mavzu almashtirish
    await page.selectOption("#lang-select", "ru");
    await expect(page.locator("[data-i18n='accuracy_unmeasured']")).toContainText("Точность");
    await page.selectOption("#lang-select", "uz");

    await page.click("#theme-toggle");
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    // Pilot arizasi
    await page.fill("#pilot-form input[name='store_name']", "Test Market");
    await page.fill("#pilot-form input[name='contact_name']", "Ali");
    await page.fill("#pilot-form input[name='phone']", "+998901112233");
    await page.click("#pilot-form button[type='submit']");
    await expect(page.locator("#pilot-msg")).toContainText("Ariza saqlandi");

    // ROI kalkulyator
    await page.click("button[data-tab='roi']");
    await page.fill("#roi-loss", "6000000");
    await page.click("#roi-calc-btn");
    await expect(page.locator("#roi-output")).toContainText("ROI");

    // Jurnalda hodisani tasdiqlash
    await page.click("button[data-tab='journal']");
    await page.click("#journal-tbody button:first-child");
    await page.click("#modal-confirm-btn");
  });
});
