import { test, expect } from '@playwright/test';

// Exercises the login page itself → must start unauthenticated (the suite-wide
// storageState from auth.setup.ts would redirect straight into the app).
test.use({ storageState: { cookies: [], origins: [] } });


const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

test.describe('Auth Flow', () => {
  test('should login successfully with valid credentials', async ({ page }) => {
    await page.goto('/login');
    await page.locator('input[type="email"]').fill(EMAIL);
    await page.locator('input[type="password"]').fill(PASSWORD);
    await page.locator('button[type="submit"]').click();

    // Verify it navigates away from login to the app
    await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 15_000 });
    
    // Verify toast or header indicating successful login or correct app structure
    const appBody = page.locator('app-tenant-layout');
    await expect(appBody).toBeVisible();
  });

  test('should show error with invalid credentials', async ({ page }) => {
    await page.goto('/login');
    await page.locator('input[type="email"]').fill('invalid@example.com');
    await page.locator('input[type="password"]').fill('wrongpassword');
    await page.locator('button[type="submit"]').click();

    // Verify error toast or message appears
    const toastError = page.locator('.toast-error, .mat-mdc-snack-bar-container');
    await expect(toastError).toBeVisible({ timeout: 10_000 });
    
    // Ensure we are still on the login page
    await expect(page).toHaveURL(/.*login/);
  });
});
