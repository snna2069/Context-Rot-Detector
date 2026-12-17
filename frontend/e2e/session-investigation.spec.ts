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
  expect(browserProblems.get(page) ?? []).toEqual([]);
});

async function openSeededSession(page: Page) {
  await page.goto("/");
  const sampleSession = page.getByRole("link", {
    name: "Release checklist review",
    exact: true,
  });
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
  });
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
