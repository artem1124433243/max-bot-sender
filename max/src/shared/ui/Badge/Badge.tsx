import type { ReactNode } from 'react';
import styles from './Badge.module.css';

type BadgeSize = 'md' | 'lg' | 'sm';
type BadgeTone = 'success' | 'danger' | 'info';

interface BadgeProps {
  children: ReactNode;
  size?: BadgeSize;
  tone?: BadgeTone;
  className?: string;
}

export function Badge({ children, size = 'md', tone = 'success', className }: BadgeProps) {
  return (
    <span className={[styles.badge, styles[size], styles[tone], className].filter(Boolean).join(' ')}>
      {children}
    </span>
  );
}
