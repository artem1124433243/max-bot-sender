import { NavLink } from 'react-router-dom';
import { ROUTES } from '@/shared/lib/routes';
import styles from './Sidebar.module.css';

const A = `${import.meta.env.BASE_URL}design`;

const NAV_ITEMS = [
  {
    to: ROUTES.dashboard,
    icon: `${A}/icon-home.png`,
    iconWidth: 36,
    iconHeight: 36,
    label: 'Главная',
    end: true,
  },
  {
    to: ROUTES.runs,
    icon: `${A}/icon-history.png`,
    iconWidth: 29,
    iconHeight: 29,
    label: 'Запуски',
    end: false,
  },
  {
    to: ROUTES.contentPlan,
    icon: `${A}/icon-calendar.png`,
    iconWidth: 29,
    iconHeight: 32,
    label: 'Контент-план',
    end: true,
  },
  {
    to: ROUTES.journal,
    icon: `${A}/icon-journal.png`,
    iconWidth: 27,
    iconHeight: 22,
    label: 'Журнал',
    end: true,
  },
];

export function Sidebar() {
  return (
    <aside className={styles.sidebar}>
      <div className={styles.brand}>
        <img className={styles.logo} src={`${A}/logo.png`} alt="Пульс — робот публикаций" />
      </div>

      <nav className={styles.nav} aria-label="Основная навигация">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) => (isActive ? `${styles.navItem} ${styles.active}` : styles.navItem)}
          >
            <img src={item.icon} alt="" width={item.iconWidth} height={item.iconHeight} />
            {item.label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
