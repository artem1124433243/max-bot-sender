export type RobotState = 'success' | 'error' | 'waiting' | 'processing';

export type RobotTone = 'green' | 'pink' | 'blue';

export type RobotBadgeTone = 'success' | 'danger' | 'info';

export interface RobotStateConfig {
  state: RobotState;
  tone: RobotTone;
  image: string;
  badge: {
    label: string;
    tone: RobotBadgeTone;
  };
  title: string;
  online: boolean;
}

export const ROBOT_STATES: Record<RobotState, RobotStateConfig> = {
  success: {
    state: 'success',
    tone: 'green',
    image: `${import.meta.env.BASE_URL}design/robot-success.png`,
    badge: { label: 'Успешно завершено', tone: 'success' },
    title: 'Работа успешно завершена',
    online: true,
  },
  error: {
    state: 'error',
    tone: 'pink',
    image: `${import.meta.env.BASE_URL}design/robot-error.png`,
    badge: { label: 'Завершено с ошибками', tone: 'danger' },
    title: 'Работа завершена с ошибками',
    online: false,
  },
  waiting: {
    state: 'waiting',
    tone: 'blue',
    image: `${import.meta.env.BASE_URL}design/robot-waiting.png`,
    badge: { label: 'Ожидает запуска', tone: 'info' },
    title: 'Робот ожидает запуска',
    online: true,
  },
  processing: {
    state: 'processing',
    tone: 'blue',
    image: `${import.meta.env.BASE_URL}design/robot-processing.png`,
    badge: { label: 'Выполняет обработку', tone: 'info' },
    title: 'Робот выполняет обработку',
    online: true,
  },
};

export const ROBOT_STATE_KEYS = Object.keys(ROBOT_STATES) as RobotState[];

export function parseRobotState(value: string | null): RobotState {
  return ROBOT_STATE_KEYS.includes(value as RobotState) ? (value as RobotState) : 'success';
}
