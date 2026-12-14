import { ROBOT_STATES } from '../model/robotStates';
import type { RobotState } from '../model/robotStates';
import styles from './RobotCard.module.css';

interface RobotCardProps {
  state: RobotState;
  processed: number;
  published: number;
  errors: number;
  nextRun: string;
}

function getCaptionLines(
  state: RobotState,
  processed: number,
  published: number,
  errors: number,
  nextRun: string,
): [string, string] {
  if (state === 'waiting') {
    return ['Следующий запуск:', nextRun];
  }
  if (state === 'error') {
    return [`Обработано: ${processed}`, `Ошибки: ${errors}`];
  }
  return [`Обработано: ${processed}`, `Успешных публикаций: ${published}`];
}

export function RobotCard({ state, processed, published, errors, nextRun }: RobotCardProps) {
  const config = ROBOT_STATES[state];
  const [firstLine, secondLine] = getCaptionLines(state, processed, published, errors, nextRun);

  return (
    <section className={`${styles.hero} ${styles[config.tone]}`}>
      <span className={`${styles.badge} ${styles[config.badge.tone]}`}>{config.badge.label}</span>

      <div className={styles.art}>
        <img src={config.image} alt="" />
      </div>

      <div className={styles.body}>
        <h2 className={styles.title}>{config.title}</h2>
        <p className={styles.caption}>{firstLine}</p>
        <p className={styles.caption}>{secondLine}</p>
      </div>
    </section>
  );
}
