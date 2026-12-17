import AxeBuilder from "@axe-core/playwright";
import {
  expect,
  test,
  type Page,
} from "@playwright/test";

const browserProblems = new WeakMap<Page, string[]>();

test.beforeEach(async ({ page }) => {
  const problems: string[] = [];
  browserProblems.set(page, problems);
  page.on("console", (message) => {
    if (message.type() === "error") {
      problems.push(`console: ${message.text()}`);
    }
  });
  page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
  page.on("requestfailed", (request) => {
    problems.push(`request failed: ${request.method()} ${request.url()}`);
  });
  page.on("response", (response) => {
    if (response.status() >= 400) {
      problems.push(`HTTP ${response.status()}: ${response.url()}`);
    }
  });
});

test.afterEach(async ({ page }) => {
  const problems = (browserProblems.get(page) ?? []).filter(
    (problem) =>
      !/^HTTP (401|429|503): .*\/api\/imports$/.test(problem) &&
      !/^console: Failed to load resource:.*(401|429|503)/.test(problem),
  );
  expect(problems).toEqual([]);
});

async function openSeededSession(page: Page) {
  await page.goto("/");
  const sampleSession = page.getByRole("link", {
    name: "Release checklist review",
    exact: true,
  }).first();
  await expect(sampleSession).toBeVisible();
  await sampleSession.click();
  await expect(
    page.getByRole("heading", { name: "Finding references by turn" }),
  ).toBeVisible();
}

async function focusWithKeyboard(
  page: Page,
  locator: ReturnType<Page["getByRole"]>,
  maxTabs = 50,
) {
  for (let index = 0; index < maxTabs; index += 1) {
    await page.keyboard.press("Tab");
    if (await locator.evaluate((element) => element === document.activeElement)) {
      return;
    }
  }
  throw new Error(`Could not focus target with ${maxTabs} Tab presses.`);
}

async function expectNoSeriousAxeViolations(page: Page) {
  const results = await new AxeBuilder({ page }).analyze();
  const seriousOrCritical = results.violations.filter(
    (violation) =>
      violation.impact === "serious" || violation.impact === "critical",
  );
  expect(
    seriousOrCritical.map(({ id, help, nodes }) => ({
      id,
      help,
      elements: nodes.map(({ target, failureSummary }) => ({
        target,
        failureSummary,
      })),
    })),
  ).toEqual([]);
}

async function chooseTraceFile(
  page: Page,
  name: string,
  content: string,
) {
  const chooserPromise = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Browse files" }).click();
  const chooser = await chooserPromise;
  await chooser.setFiles({
    name,
    mimeType: "application/x-ndjson",
    buffer: Buffer.from(content),
  });
}

test("follows a cited turn to its highlighted tool-result source", async ({
  page,
}) => {
  await openSeededSession(page);
  await expectNoSeriousAxeViolations(page);

  const citedTurn = page.getByRole("link", {
    name: /Turn 2: 1 verified finding cites this turn/,
  });
  await expect(citedTurn).toBeVisible();
  await citedTurn.click();

  await expect(
    page.getByRole("heading", { name: "Tool-result neglect" }),
  ).toBeVisible();
  const source = page.getByRole("region", { name: "Stored source" });
  await expect(source.locator("mark")).toHaveText("migration pending");
  await expectNoSeriousAxeViolations(page);
});

test("navigates session views by keyboard and passes serious/critical axe checks", async ({
  page,
}) => {
  await page.goto("/");
  const sampleSession = page.getByRole("link", {
    name: "Release checklist review",
    exact: true,
  }).first();
  await expect(sampleSession).toBeVisible();
  await focusWithKeyboard(page, sampleSession);
  await expect(sampleSession).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("heading", { name: "Finding references by turn" }),
  ).toBeVisible();
  await expectNoSeriousAxeViolations(page);

  const navigation = page.getByRole("navigation", { name: "Session views" });
  const views = [
    {
      label: "Context Health",
      ready: () => page.getByRole("heading", { name: "Health over time" }),
    },
    {
      label: "Detection Events",
      ready: () =>
        page.getByRole("link", { name: "Medium Tool-result neglect" }),
    },
    {
      label: "Hallucination Analysis",
      ready: () =>
        page.getByText(/These are automated, evidence-based classifications/),
    },
  ];

  for (const view of views) {
    const link = navigation.getByRole("link", { name: view.label });
    await focusWithKeyboard(page, link);
    await expect(link).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(view.ready()).toBeVisible();
    await expectNoSeriousAxeViolations(page);
  }
});

test("keeps the session timeline within common viewport widths", async ({
  page,
}) => {
  await openSeededSession(page);

  for (const width of [360, 768, 1920]) {
    await page.setViewportSize({ width, height: 900 });
    const dimensions = await page.evaluate(() => ({
      clientWidth: document.documentElement.clientWidth,
      scrollWidth: document.documentElement.scrollWidth,
      overflowingElements: Array.from(document.body.querySelectorAll("*"))
        .map((element) => {
          const bounds = element.getBoundingClientRect();
          return {
            tag: element.tagName,
            id: element.id,
            className: String(element.className).slice(0, 100),
            left: Math.round(bounds.left),
            right: Math.round(bounds.right),
            scrollWidth: element.scrollWidth,
            clientWidth: element.clientWidth,
          };
        })
        .filter((element) => element.right > document.documentElement.clientWidth)
        .slice(0, 10),
    }));
    expect(
      dimensions.scrollWidth,
      `horizontal overflow at ${width}px viewport: ${JSON.stringify(dimensions.overflowingElements)}`,
    ).toBeLessThanOrEqual(dimensions.clientWidth);
  }
});

test("captures stable desktop and mobile visual baselines", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Sessions", exact: true }),
  ).toBeVisible();

  await page.setViewportSize({ width: 1920, height: 1080 });
  await expect(page).toHaveScreenshot("sessions-desktop.png", {
    fullPage: true,
  });

  await page.setViewportSize({ width: 360, height: 800 });
  await expect(page).toHaveScreenshot("sessions-mobile.png", {
    fullPage: true,
  });
});

test("uploads a trace and shows the imported-session link", async ({ page }) => {
  test.setTimeout(60_000);
  await page.goto("/");
  await chooseTraceFile(
    page,
    "browser-validation.jsonl",
      '{"role":"user","content":"Release the service"}\n' +
        '{"role":"assistant","content":"Migration pending"}\n',
  );
  await expect(
    page.getByRole("button", { name: "Import trace" }),
  ).toBeEnabled();
  await page.getByRole("textbox", { name: "Session name" }).fill(
    "Browser validation trace",
  );
  await page.getByRole("button", { name: "Import trace" }).click();

  await expect(page.getByRole("status", { name: "Import result" })).toContainText("Imported 2 messages.");
  await expect(page.getByRole("link", { name: "Open session" })).toBeVisible();
});

for (const scenario of [
  {
    name: "authentication failure",
    status: 401,
    detail: "Authentication required",
    expected: "Authentication required",
  },
  {
    name: "rate limit",
    status: 429,
    detail: "Too many requests",
    expected: "Rate limit reached",
  },
  {
    name: "API outage",
    status: 503,
    detail: "Backend unavailable",
    expected: "API unavailable",
  },
] as const) {
  test(`renders ${scenario.name} without a green success state`, async ({
    page,
  }) => {
    test.setTimeout(60_000);
    await page.route("**/api/imports", async (route) => {
      await route.fulfill({
        status: scenario.status,
        contentType: "application/json",
        body: JSON.stringify({ detail: scenario.detail }),
      });
    });
    await page.goto("/");

    await chooseTraceFile(
      page,
      "failure-test.jsonl",
      '{"role":"user","content":"hello"}\n',
    );
    await expect(
      page.getByRole("button", { name: "Import trace" }),
    ).toBeEnabled();
    await page.getByRole("textbox", { name: "Session name" }).fill(
      "Failure-state trace",
    );
    await page.getByRole("button", { name: "Import trace" }).click();

    await expect(
      page.getByText(scenario.expected, { exact: false }),
    ).toBeVisible();
    await expect(page.getByRole("status", { name: "Import result" })).toHaveCount(0);
  });
}
