import type { Meta, StoryObj } from '@storybook/angular';
import { moduleMetadata } from '@storybook/angular';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';

/**
 * IVAP buttons are Angular Material. Document the canonical variants here;
 * full Storybook preview wiring is a follow-up (docs/design-tokens.md).
 */
const meta: Meta = {
  title: 'UI/Button',
  decorators: [
    moduleMetadata({
      imports: [MatButtonModule, MatIconModule],
    }),
  ],
  render: () => ({
    template: `
      <div class="flex flex-wrap gap-3 p-4">
        <button mat-flat-button color="primary">Primary</button>
        <button mat-stroked-button>Cancel</button>
        <button mat-button>Tertiary</button>
        <button mat-flat-button color="warn">Destructive</button>
      </div>
    `,
  }),
};
export default meta;

type Story = StoryObj;

export const Variants: Story = {};
