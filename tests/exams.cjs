const { chromium } = require(
  process.env.PLAYWRIGHT_MODULE || "playwright-core",
);
const base = process.env.TEST_URL;
if (!base || !/^http:\/\/127\.0\.0\.1:\d+$/.test(base))
  throw Error("Supply an isolated loopback TEST_URL");
(async () => {
  const b = await chromium.launch({
    executablePath: process.env.BROWSER_EXECUTABLE,
    args: process.env.BROWSER_NO_SANDBOX ? ["--no-sandbox"] : [],
  });
  async function login(name, password) {
    const p = await b.newPage();
    p.setDefaultTimeout(9000);
    p.on("pageerror", console.error);
    await p.goto(base + "/login");
    await p.locator("#reg_no").fill(name);
    await p.locator("input[type=password]").fill(password);
    await p.getByRole("button", { name: "Sign in" }).click();
    return p;
  }
  try {
    const a = await login(
      process.env.TEST_TEACHER,
      process.env.TEST_TEACHER_PASSWORD,
    );
    await a.getByText("Schedule exams and download results").click();
    const name = "Practical " + Date.now();
    for (const title of [name, name + " offline"]) {
      await a.getByLabel("Title").fill(title);
      await a.getByLabel("Minutes").fill("1");
      await a.getByLabel("Questions", { exact: true }).fill("6");
      await a.getByLabel("Allow hints").check();
      await a.getByRole("button", { name: "Schedule exam" }).click();
      await a.getByText(title, { exact: true }).waitFor();
    }
    const p = await login(
      process.env.TEST_STUDENT,
      process.env.TEST_STUDENT_PASSWORD,
    );
    p.on("response", (r) => {
      if (r.status() >= 400) console.log(r.status(), r.url());
    });
    await p.getByRole("button", { name: "Exams", exact: true }).click();
    const row = p
      .locator("article")
      .filter({ has: p.getByText(name, { exact: true }) });
    await row.getByText("Start exam").click();
    await p.frameLocator("iframe").locator(".xterm-screen").click();
    await p.keyboard.type(
      "echo ready > plan.txt && git add . && git commit -m test && git tag v2.0",
    );
    await p.keyboard.press("Enter");
    await p.waitForTimeout(700);
    await p.setViewportSize({ width: 375, height: 812 });
    if (
      await p.locator("main").evaluate((el) => el.scrollWidth > el.clientWidth)
    )
      throw Error("Mobile layout overflow");
    await p.reload();
    await row.getByText("Resume exam").click();
    await p.frameLocator("iframe").locator(".xterm-screen").waitFor();
    await p.getByText("Submit exam").click();
    await p.getByText("Submit now").click();
    await row.getByText("Score 15 / 60").waitFor();
    console.log("resume and scoring passed");
    const csv = await a
      .locator("article")
      .filter({ has: a.getByText(name, { exact: true }) })
      .locator("a")
      .getAttribute("href");
    if (
      !(
        await (await a.request.get(new URL(csv, a.url()).href)).text()
      ).includes(",Graded,15.0,60,")
    )
      throw Error("CSV score mismatch");
    await p
      .locator("article")
      .filter({ hasText: name + " offline" })
      .getByText("Start exam")
      .click();
    await p.frameLocator("iframe").locator(".xterm-screen").click();
    await p.keyboard.type(
      "echo ready > plan.txt && git add . && git commit -m test",
    );
    await p.keyboard.press("Enter");
    await p.waitForTimeout(500);
    await p.close();
    const download = await a
      .locator("article")
      .filter({ hasText: name + " offline" })
      .locator("a")
      .getAttribute("href");
    for (let i = 0; i < 45; i++) {
      await new Promise((resolve) => setTimeout(resolve, 2000));
      if (
        (
          await (await a.request.get(new URL(download, a.url()).href)).text()
        ).includes(",Graded,10.0,60,")
      )
        return console.log("Automatic submission passed");
    }
    throw Error("No automatic submission");
  } finally {
    await b.close();
  }
})();
