import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  forbidOnly: !!process.env.CI,
  webServer: { command: "npm run preview -- --port 4173", port: 4173, reuseExistingServer: !process.env.CI },
  use: { baseURL: "http://localhost:4173", channel: "chrome" }, // the browser already on the machine
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 900 } } },
    { name: "tablet", use: { viewport: { width: 820, height: 1180 } } },
    { name: "phone", use: { ...devices["Pixel 7"], channel: "chrome", viewport: { width: 360, height: 740 } } },
  ],
});
