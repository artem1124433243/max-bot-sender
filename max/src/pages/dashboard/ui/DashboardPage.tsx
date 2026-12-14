import { Link, useSearchParams } from 'react-router-dom';
import { Sidebar } from '@/widgets/sidebar';
import { RobotCard } from '@/entities/robot';
import { Topbar } from '@/widgets/topbar';
import { Badge } from '@/shared/ui/Badge/Badge';
import { IconArrowRight, IconChevronRight } from '@/shared/ui/icons';
import { ROUTES } from '@/shared/lib/routes';
import { withToken } from '@/shared/auth/session';
import { ROBOT_STATES, ROBOT_STATE_KEYS, parseRobotState } from '@/entities/robot';
import type { RobotState } from '@/entities/robot';
import { useDashboard } from '@/entities/dashboard';
import { mapBackendRun } from '@/entities/run';
import styles from './DashboardPage.module.css';

const A = `${import.meta.env.BASE_URL}design`;

const PLAN_BADGES: Record<string, { label: string; tone: 'success' | 'danger' | 'info' }> = {
  actual: { label: 'Актуален', tone: 'success' },
  expired: { label: 'Истёк', tone: 'danger' },
  planned: { label: 'Запланирован', tone: 'info' },
  missing: { label: 'Нет плана', tone: 'danger' },
};

function formatDelta(value: number | null): string {
  if (value === null) return '—';
  if (value === 0) return '+0%';
  return `${value > 0 ? '+' : '−'}${Math.abs(value)}%`;
}

function percentChange(current: number, previous: number | undefined): number | null {
  if (previous === undefined || previous === 0) return null;
  return Math.round(((current - previous) / previous) * 100);
}

function formatNextRun(value: string | null, timezone: string): string {
  if (!value) return '—';
  const run = new Date(value);
  const now = new Date();
  const sameDay = run.toDateString() === now.toDateString();
  const time = `${String(run.getHours()).padStart(2, '0')}:${String(run.getMinutes()).padStart(2, '0')}`;
  if (sameDay) return `сегодня в ${time}`;
  const tomorrow = new Date(now);
  tomorrow.setDate(now.getDate() + 1);
  if (run.toDateString() === tomorrow.toDateString()) return `завтра в ${time}`;
  return `${run.getDate()} ${run.toLocaleString('ru-RU', { month: 'long' })} в ${time} (${timezone})`;
}

export function DashboardPage() {
  const [searchParams] = useSearchParams();
  const { data, isLoading, isError } = useDashboard();

  const lastRun = data?.last_run ?? null;
  const prevRun = data?.prev_run ?? null;
  const runs = (data?.recent_runs ?? []).map(mapBackendRun).slice(0, 4);

  const channels = lastRun ? lastRun.channels_total : 0;
  const published = lastRun ? lastRun.channels_sent : 0;
  const errors = lastRun ? lastRun.channels_failed : 0;

  const channelsDelta = lastRun
    ? percentChange(channels, prevRun ? prevRun.channels_total : undefined)
    : null;
  const publishedDelta = lastRun
    ? percentChange(published, prevRun ? prevRun.channels_sent : undefined)
    : null;
  const errorsDelta = lastRun
    ? percentChange(errors, prevRun ? prevRun.channels_failed : undefined)
    : null;

  const robotParam = searchParams.get('robot');
  const derivedState = (data?.robot.state ?? 'waiting') as RobotState;
  const robotState =
    robotParam && ROBOT_STATE_KEYS.includes(robotParam as RobotState)
      ? parseRobotState(robotParam)
      : derivedState;
  const robotConfig = ROBOT_STATES[robotState];

  const plan = data?.plan;
  const planBadge = PLAN_BADGES[plan?.status ?? 'missing'];
  const nextRun = formatNextRun(data?.robot.next_run_at ?? null, data?.robot.timezone ?? '');
  const journal = data?.journal;

  const progress = channels > 0 ? Math.round((published / channels) * 100) : 0;
  const hasIssues = errors > 0;

  return (
    <div className={styles.page}>
      <Sidebar />

      <main className={styles.main}>
        <div className={styles.topbarWrap}>
          <Topbar
            title="Главная"
            subtitle="Состояние автоматической рассылки"
            size="lg"
            online={robotConfig.online}
          />
        </div>

        {isError && <p className={styles.runsEmpty}>Бэкенд недоступен — данные не загрузились.</p>}
        {isLoading && <p className={styles.runsEmpty}>Загружаем данные…</p>}

        {!isLoading && !isError && (
          <>
            <div className={styles.rowTop}>
              <RobotCard
                state={robotState}
                processed={channels}
                published={published}
                errors={errors}
                nextRun={nextRun}
              />

              <section className={`${styles.metric} ${styles.metricBlue}`}>
                <img className={styles.metricIcon} src={`${A}/icon-megaphone.svg`} alt="" width={48} height={46} />
                <div className={styles.metricLabel}>Всего каналов</div>
                <div className={styles.metricNum}>{data?.channels.active ?? 0}</div>
                <span className={`${styles.trend} ${styles.trendBlue}`}>
                  {channelsDelta !== null && (
                    <img
                      src={channelsDelta < 0 ? `${A}/arrow-down-red.svg` : `${A}/arrow-up-blue.svg`}
                      alt=""
                      width={15}
                      height={20}
                    />
                  )}
                  {formatDelta(channelsDelta)}
                </span>
              </section>

              <section className={`${styles.metric} ${styles.metricGreen}`}>
                <img className={styles.metricIcon} src={`${A}/icon-success.svg`} alt="" width={48} height={48} />
                <div className={styles.metricLabel}>Успешно</div>
                <div className={styles.metricNum}>{published}</div>
                <span className={`${styles.trend} ${styles.trendGreen}`}>
                  {publishedDelta !== null && (
                    <img
                      src={publishedDelta < 0 ? `${A}/arrow-down-red.svg` : `${A}/arrow-up-green.svg`}
                      alt=""
                      width={15}
                      height={20}
                    />
                  )}
                  {formatDelta(publishedDelta)}
                </span>
              </section>

              <section className={`${styles.metric} ${styles.metricRed}`}>
                <img className={styles.metricIcon} src={`${A}/icon-error.svg`} alt="" width={48} height={48} />
                <div className={styles.metricLabel}>Ошибки</div>
                <div className={styles.metricNum}>{errors}</div>
                <span className={`${styles.trend} ${styles.trendRed}`}>
                  {errorsDelta !== null && (
                    <img
                      src={errorsDelta < 0 ? `${A}/arrow-down-red.svg` : `${A}/arrow-up-green.svg`}
                      alt=""
                      width={15}
                      height={20}
                    />
                  )}
                  {formatDelta(errorsDelta)}
                </span>
              </section>
            </div>

            <div className={styles.rowMiddle}>
              <div className={styles.col}>
                <section className={styles.mailing}>
                  <div className={styles.cardHead}>
                    <h3 className={styles.headTitle}>
                      <img src={`${A}/icon-mailing.svg`} alt="" width={44} height={30} />
                      Выполнение рассылки
                    </h3>
                    <span className={styles.counter}>
                      {published} из {channels}
                    </span>
                  </div>
                  <div className={styles.progress}>
                    <div className={styles.progressFill} style={{ width: `${progress}%` }} />
                  </div>
                  <div className={styles.mailingMeta}>
                    <span className={styles.mailingMetaItem}>
                      <img src={`${A}/icon-clock.svg`} alt="" width={21} height={21} />
                      Завершено: {lastRun ? lastRun.finished_at?.slice(11, 16) ?? '—' : '—'}
                    </span>
                    <span className={styles.mailingNext}>Следующий запуск: {nextRun}</span>
                  </div>
                </section>

                <div className={styles.rowBottom}>
                  <section className={styles.plan}>
                    <div className={styles.cardHead}>
                      <h3 className={styles.headTitle}>
                        <img src={`${A}/icon-calendar.svg`} alt="" width={39} height={43} />
                        Контент-план
                      </h3>
                      <Badge tone={planBadge.tone}>{planBadge.label}</Badge>
                    </div>
                    <div className={styles.planPeriod}>{plan?.label ?? '—'}</div>
                    <div className={styles.planNote}>{plan?.note ?? 'Данные загружаются'}</div>
                    <Link to={ROUTES.contentPlan} className={styles.planMore}>
                      Подробнее <IconArrowRight width={17} height={17} />
                    </Link>
                  </section>

                  <section className={styles.issues}>
                    <div className={styles.cardHead}>
                      <h3 className={styles.headTitle}>
                        <img src={`${A}/icon-error.svg`} alt="" width={38} height={38} />
                        Обнаруженные проблемы
                      </h3>
                    </div>
                    <div className={styles.issuesCount}>
                      {errors} {errors === 1 ? 'ошибка' : errors >= 2 && errors <= 4 ? 'ошибки' : 'ошибок'}
                    </div>
                    <div className={styles.issuesLabel}>
                      {hasIssues ? 'Требуется проверка' : 'Ошибок за последний запуск нет'}
                    </div>
                    <Link
                      to={lastRun ? `/issues?run=${lastRun.id}` : ROUTES.issues}
                      className={styles.issuesMore}
                    >
                      К ошибкам <IconArrowRight width={17} height={17} />
                    </Link>
                  </section>
                </div>
              </div>

              <section className={styles.runs}>
                <div className={styles.cardHead}>
                  <h3 className={styles.headTitle}>
                    <img src={`${A}/icon-clock.svg`} alt="" width={37} height={37} />
                    Последние запуски
                  </h3>
                  <Link to={ROUTES.runs} className={styles.link}>
                    Все запуски <IconArrowRight width={17} height={17} />
                  </Link>
                </div>
                <ul className={styles.runsList}>
                  {runs.map((run) => (
                    <li key={run.id}>
                      <Link to={ROUTES.run(run.id)} className={styles.run}>
                        <img
                          className={styles.runOk}
                          src={run.errors > 0 ? `${A}/icon-error.svg` : `${A}/icon-check.svg`}
                          alt=""
                          width={30}
                          height={30}
                        />
                        <span className={styles.runText}>
                          <b>
                            {run.day} {run.month}, {run.time}
                          </b>
                          <span>
                            {run.channels} каналов · {run.published} публикаций · {run.errors} ошибок
                          </span>
                        </span>
                        <IconChevronRight width={19} height={19} className={styles.runChevron} />
                      </Link>
                    </li>
                  ))}
                </ul>
                {runs.length === 0 && <p className={styles.runsEmpty}>Запусков пока нет.</p>}
              </section>
            </div>

            <section className={styles.journal}>
              <div className={styles.journalIcon}>
                <img src={`${A}/icon-file.svg`} alt="" width={29} height={35} />
              </div>
              <div className={styles.journalBody}>
                <div className={styles.journalTitle}>Последний журнал публикаций</div>
                <div className={styles.journalSub}>
                  Журнал от {journal?.date ? journal.date.split('-').reverse().join('.') : '—'}
                </div>
                <div className={styles.journalMeta}>
                  Обновлен в {journal?.updated_at?.slice(11, 16) ?? '—'} ·{' '}
                  {journal?.publications ?? 0} записей
                </div>
              </div>
              <a href={withToken(ROUTES.journalExport)} className={styles.download} download>
                <img src={`${A}/icon-download.svg`} alt="" width={37} height={29} />
                Скачать файл
              </a>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
