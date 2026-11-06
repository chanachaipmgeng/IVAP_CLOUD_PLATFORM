import type { Meta, StoryObj } from '@storybook/angular';
import { EmptyStateComponent } from './empty-state.component';

/**
 * Storybook follow-up: preview.ts still needs TranslateModule + Material providers.
 * This file documents the canonical EmptyState API for when wiring is complete.
 */
const meta: Meta<EmptyStateComponent> = {
  title: 'UI/EmptyState',
  component: EmptyStateComponent,
};
export default meta;

type Story = StoryObj<EmptyStateComponent>;

export const Default: Story = {
  args: {
    icon: 'inbox',
    title: 'Nothing here yet',
    subtitle: 'Create an item to get started.',
    compact: false,
  },
};
