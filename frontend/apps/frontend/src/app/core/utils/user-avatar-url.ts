import { UserResponse } from '@app/core/models';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';

export function userAvatarUrl(user: UserResponse | null | undefined): string | null {
  if (!user?.avatar_url) return null;
  return resolveApiMediaUrl(user.avatar_url);
}

export function userInitials(name: string | null | undefined): string {
  const t = (name ?? '').trim();
  if (!t) return '?';
  const parts = t.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0].charAt(0) + parts[parts.length - 1].charAt(0)).toUpperCase();
  }
  return t.charAt(0).toUpperCase();
}
