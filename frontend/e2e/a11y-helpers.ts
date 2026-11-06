import { expect, type Page } from '@playwright/test';
import path from 'node:path';

/**
 * axe-core is vendored under e2e/vendor (no npm install into the shared clone).
 * Fail the smoke on critical/serious impacts only — moderate/minor are logged.
 */
export async function injectAxe(page: Page): Promise<void> {
  const axePath = path.join(__dirname, 'vendor', 'axe.min.js');
  await page.addScriptTag({ path: axePath });
}

export type AxeViolation = {
  id: string;
  impact?: string | null;
  help: string;
  nodes: { target: string[] }[];
};

export async function runAxe(page: Page): Promise<AxeViolation[]> {
  return page.evaluate(async () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const axe = (window as any).axe;
    if (!axe) return [];
    const result = await axe.run(document, {
      runOnly: {
        type: 'tag',
        values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'],
      },
    });
    return (result.violations ?? []).map(
      (v: { id: string; impact?: string; help: string; nodes: { target: string[] }[] }) => ({
        id: v.id,
        impact: v.impact ?? null,
        help: v.help,
        nodes: (v.nodes ?? []).slice(0, 5).map((n) => ({ target: n.target ?? [] })),
      }),
    );
  });
}

export async function expectNoCriticalA11y(page: Page, routeLabel: string): Promise<void> {
  await injectAxe(page);
  const violations = await runAxe(page);
  const blocking = violations.filter(
    (v) => v.impact === 'critical' || v.impact === 'serious',
  );
  if (blocking.length) {
    const summary = blocking
      .map(
        (v) =>
          `[${v.impact}] ${v.id}: ${v.help} → ${v.nodes.map((n) => n.target.join(' ')).join('; ')}`,
      )
      .join('\n');
    expect(blocking, `a11y critical/serious on ${routeLabel}:\n${summary}`).toEqual([]);
  }
}

export async function assertPageChrome(page: Page): Promise<void> {
  await expect(page.locator('h1').first()).toBeVisible({ timeout: 15_000 });
  await expect(page.locator('h1')).toHaveCount(1);
  await expect(page.locator('html')).toHaveAttribute('lang', 'th');
}
