import type { Meta, StoryObj } from '@storybook/angular';
import { moduleMetadata } from '@storybook/angular';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { FormsModule } from '@angular/forms';

/** Material outlined field pattern used with IvapFormFieldDirective. */
const meta: Meta = {
  title: 'UI/Input',
  decorators: [
    moduleMetadata({
      imports: [MatFormFieldModule, MatInputModule, FormsModule],
    }),
  ],
  render: () => ({
    template: `
      <mat-form-field appearance="outline" class="w-72">
        <mat-label>Search</mat-label>
        <input matInput placeholder="Filter…" />
      </mat-form-field>
    `,
  }),
};
export default meta;

type Story = StoryObj;

export const Outline: Story = {};
