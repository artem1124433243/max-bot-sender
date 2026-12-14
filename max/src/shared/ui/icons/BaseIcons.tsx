import type { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement>;

const base = {
  width: 20,
  height: 20,
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.8,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
};

export function IconHome(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="M3 10.5 12 3l9 7.5" />
      <path d="M5 9.5V21h14V9.5" />
    </svg>
  );
}

export function IconHistory(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="M3.5 12a8.5 8.5 0 1 0 2.5-6L3.5 8.5" />
      <path d="M3.5 3.5v5h5" />
      <path d="M12 7.5V12l3 2" />
    </svg>
  );
}

export function IconMegaphone(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="M3 10v4a1 1 0 0 0 1 1h2l4 5V4L6 9H4a1 1 0 0 0-1 1z" />
      <path d="M14 8.5a4 4 0 0 1 0 7" />
      <path d="M17 6.5a8 8 0 0 1 0 11" />
    </svg>
  );
}

export function IconCheckCircle(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <circle cx="12" cy="12" r="9.5" />
      <path d="m7.5 12.5 3 3 6-6.5" />
    </svg>
  );
}

export function IconAlertCircle(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <circle cx="12" cy="12" r="9.5" />
      <path d="M12 7.5v5" />
      <path d="M12 16.5h.01" />
    </svg>
  );
}

export function IconCalendar(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <rect x="3" y="5" width="18" height="16" rx="2.5" />
      <path d="M8 3v4M16 3v4M3 9.5h18" />
      <path d="M8 13h.01M12 13h.01M16 13h.01" />
    </svg>
  );
}

export function IconFile(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" />
      <path d="M14 2v6h6" />
    </svg>
  );
}

export function IconArrowRight(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="M4 12h16" />
      <path d="m13 6 6 6-6 6" />
    </svg>
  );
}

export function IconChevronRight(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="m9 6 6 6-6 6" />
    </svg>
  );
}

export function IconClock(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <circle cx="12" cy="12" r="9.5" />
      <path d="M12 7v5l3.5 2" />
    </svg>
  );
}

export function IconBell(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
      <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
    </svg>
  );
}

export function IconUser(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z" />
      <path d="M4 20.5c1.2-3.2 4.2-5 8-5s6.8 1.8 8 5" />
    </svg>
  );
}

export function IconDownload(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="M12 3v11" />
      <path d="m7.5 10.5 4.5 4.5 4.5-4.5" />
      <path d="M4 19.5h16" />
    </svg>
  );
}

export function IconTrendingUp(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="m3 17 6-6 4 4 8-8" />
      <path d="M14 7h7v7" />
    </svg>
  );
}

export function IconTrendingDown(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <path d="m3 7 6 6 4-4 8 8" />
      <path d="M14 17h7v-7" />
    </svg>
  );
}

export function IconUploadArrow(props: IconProps) {
  return (
    <svg {...base} {...props}>
      <rect x="4" y="8" width="16" height="12" rx="2" />
      <path d="M12 4v6" />
      <path d="m9 7 3-3 3 3" />
    </svg>
  );
}

/**
 * Мультяшная иллюстрация робота из макета:
 * бежевый корпус, тёмный экран с дугами-глазами, антенна, галочка успеха.
 */
export function IconRobot(props: IconProps) {
  return (
    <svg viewBox="0 0 120 120" width={100} height={100} fill="none" {...props}>
      {/* корпус */}
      <rect x="30" y="42" width="60" height="52" rx="16" fill="#F3EAD8" />
      <rect x="30" y="52" width="60" height="14" rx="7" fill="#D9E6FF" />
      {/* голова */}
      <rect x="36" y="10" width="48" height="40" rx="13" fill="#F3EAD8" />
      {/* экран лица */}
      <rect x="42" y="17" width="36" height="26" rx="9" fill="#131C33" />
      {/* глаза-дуги */}
      <path d="M48 26c2.5-2.5 5-2.5 7.5 0" stroke="#7FB0FF" strokeWidth="2.4" strokeLinecap="round" />
      <path d="M64.5 26c2.5-2.5 5-2.5 7.5 0" stroke="#7FB0FF" strokeWidth="2.4" strokeLinecap="round" />
      {/* рот */}
      <path d="M53 34c3 2.5 11 2.5 14 0" stroke="#7FB0FF" strokeWidth="2.4" strokeLinecap="round" />
      {/* антенна */}
      <path d="M60 10V4" stroke="#131C33" strokeWidth="3" strokeLinecap="round" />
      <circle cx="60" cy="4" r="3.6" fill="#7FB0FF" />
      {/* уши */}
      <circle cx="36" cy="30" r="6" fill="#D9E6FF" />
      <circle cx="84" cy="30" r="6" fill="#D9E6FF" />
      <circle cx="36" cy="30" r="2.6" fill="#7FB0FF" />
      <circle cx="84" cy="30" r="2.6" fill="#7FB0FF" />
      {/* руки */}
      <path d="M30 58c-5 3-7 9-7 15" stroke="#F3EAD8" strokeWidth="7" strokeLinecap="round" />
      <path d="M90 58c5 3 7 9 7 15" stroke="#F3EAD8" strokeWidth="7" strokeLinecap="round" />
      {/* ножки */}
      <path d="M44 94v10M76 94v10" stroke="#F3EAD8" strokeWidth="7" strokeLinecap="round" />
      {/* галочка успеха */}
      <circle cx="96" cy="98" r="13" fill="#38B66A" />
      <path d="m90 98 4.5 4.5L103 93" stroke="#fff" strokeWidth="3.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}