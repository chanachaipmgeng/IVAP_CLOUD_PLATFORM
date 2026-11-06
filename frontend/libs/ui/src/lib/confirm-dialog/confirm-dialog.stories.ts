import type { Meta, StoryObj } from '@storybook/angular';
import { ConfirmDialogComponent } from './confirm-dialog.component';

/** Dialog story stub — needs MatDialog harness in preview (follow-up). */
const meta: Meta<ConfirmDialogComponent> = {
  title: 'UI/Dialog',
  component: ConfirmDialogComponent,
};
export default meta;

type Story = StoryObj<ConfirmDialogComponent>;

export const Confirm: Story = {
  args: {},
};
