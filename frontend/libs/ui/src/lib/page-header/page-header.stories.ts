import type { Meta, StoryObj } from '@storybook/angular';
import { PageHeaderComponent } from './page-header.component';

/** Storybook follow-up — see docs/design-tokens.md. */
const meta: Meta<PageHeaderComponent> = {
  title: 'UI/PageHeader',
  component: PageHeaderComponent,
};
export default meta;

type Story = StoryObj<PageHeaderComponent>;

export const Default: Story = {
  args: {
    title: 'Pipelines',
    subtitle: 'Manage detection pipelines for this site.',
    icon: 'account_tree',
  },
};
