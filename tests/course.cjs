const { chromium } = require(
  process.env.PLAYWRIGHT_MODULE || "playwright-core",
);
const { execFileSync } = require("child_process");
const fs = require("fs");
const dir = fs.mkdtempSync(require("os").tmpdir() + "/learn-git-browser-");
const base = process.env.TEST_URL;
if (!base || !/^http:\/\/127\.0\.0\.1:\d+$/.test(base))
  throw Error("Supply an isolated loopback TEST_URL");
console.log(dir);
(async () => {
  const b = await chromium.launch({
    executablePath: process.env.BROWSER_EXECUTABLE,
    args: process.env.BROWSER_NO_SANDBOX ? ["--no-sandbox"] : [],
  });
  const p = await b.newPage({ viewport: { width: 1250, height: 790 } });
  p.setDefaultTimeout(8000);
  p.on("pageerror", (e) => {
    console.error(e);
    process.exitCode = 1;
  });
  p.on("response", (r) => {
    if (r.status() >= 400) console.log(r.status(), r.url());
  });
  const user = "lgtest" + Date.now();
  fs.appendFileSync(dir + "/users", user + "\n");
  try {
    await p.goto(base + "/login");
    await p.getByText("Create an account").click();
    await p.locator("#reg_no").fill(user);
    await p.locator("input[type=password]").fill("demo-password");
    await p.getByText("Create account", { exact: true }).click();
    await p.getByText(/saved it/).click();
    await p.waitForSelector("iframe");
    await p.frameLocator("iframe").locator(".xterm-screen").waitFor();
    await p.waitForTimeout(4200);
    await p.screenshot({ path: dir + "/start.png" });
    console.log(
      user,
      await p
        .frames()[1]
        .locator("body")
        .innerText()
        .then((t) => t.slice(-200)),
    );
    await p.getByText("Hint", { exact: true }).click();
    await p.getByText("Next hint").click();
    await p.getByText("Next hint").click();
    await p.getByText("Hide", { exact: true }).click();
    await p.setViewportSize({ width: 375, height: 812 });
    await p.screenshot({ path: dir + "/mobile.png" });
    await p.setViewportSize({ width: 1250, height: 790 });
    const steps = JSON.parse(fs.readFileSync("tests/course.json"));
    for (let i = 0; i < steps.length; i++) {
      const [title, cmd] = steps[i];
      await p.getByRole("heading", { name: title, exact: true }).waitFor();
      if (i === 0) {
        await p.frameLocator("iframe").locator(".xterm-screen").click();
        await p.keyboard.type("git init");
        await p.keyboard.press("Enter");
        await p.waitForTimeout(500);
      } else
        execFileSync("docker", [
          "exec",
          "workspace-" + user,
          "bash",
          "-ec",
          cmd,
        ]);
      const response = p.waitForResponse((r) => r.url().endsWith("/check"));
      await p.getByText("Check progress").click();
      const result = await (await response).json();
      if (!result.passed) throw Error(JSON.stringify(result));
      if (i % 10 === 9) console.log("passed", i + 1);
      if (i === 29) {
        await p.getByRole("heading", { name: "Start a release lab" }).waitFor();
        await p.getByLabel("Repository").selectOption("practice");
        await p.locator(".commits button").first().click();
        await p.locator(".detail").waitFor();
        await p.getByTitle("Refresh graph").click();
        await p.waitForTimeout(500);
        await p.screenshot({ path: dir + "/graph.png" });
      }
    }
    await p.getByText("700 XP", { exact: false }).first().waitFor();
    await p.reload();
    await p.getByText("700 XP", { exact: false }).first().waitFor();
    await p.getByRole("button", { name: /700 XP/ }).click();
    await p.getByText(/day streak/).waitFor();
    await p.pdf({ path: dir + "/certificate.pdf" });
    console.log("Progress persisted");
  } catch (e) {
    console.error(e);
    await p.screenshot({ path: dir + "/error.png" });
    process.exitCode = 1;
  } finally {
    await b.close();
  }
})();
