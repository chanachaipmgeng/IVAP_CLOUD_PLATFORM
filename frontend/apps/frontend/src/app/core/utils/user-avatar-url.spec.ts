import { userAvatarUrl, userInitials } from './user-avatar-url';

describe('user-avatar-url', () => {
  it('userInitials handles empty, single, and multi-word names', () => {
    expect(userInitials(null)).toBe('?');
    expect(userInitials('alice')).toBe('A');
    expect(userInitials('Alice Wonder')).toBe('AW');
  });

  it('userAvatarUrl returns null without avatar', () => {
    expect(userAvatarUrl(null)).toBeNull();
    expect(userAvatarUrl({ avatar_url: null } as never)).toBeNull();
  });
});
