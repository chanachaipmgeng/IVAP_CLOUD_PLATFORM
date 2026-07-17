import type { Meta, StoryObj } from '@storybook/angular';
import { SkeletonLoaderComponent } from './skeleton-loader.component';

const meta: Meta<SkeletonLoaderComponent> = {
  title: 'Shared/SkeletonLoader',
  component: SkeletonLoaderComponent,
  tags: ['autodocs'],
  argTypes: {
    count: { control: 'number' },
    type: { control: 'radio', options: ['line', 'card'] },
    height: { control: 'text' },
    width: { control: 'text' },
    containerClass: { control: 'text' },
    itemClass: { control: 'text' },
  },
};

export default meta;
type Story = StoryObj<SkeletonLoaderComponent>;

export const Default: Story = {
  args: {
    count: 1,
    type: 'line',
    height: '20px',
    width: '100%',
  },
};

export const CardType: Story = {
  args: {
    count: 3,
    type: 'card',
    height: '120px',
    width: '100%',
    itemClass: 'mb-4',
  },
};

export const MultiLine: Story = {
  args: {
    count: 5,
    type: 'line',
    height: '16px',
    width: '100%',
  },
};
