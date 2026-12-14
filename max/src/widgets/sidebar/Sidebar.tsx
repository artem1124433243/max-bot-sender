import { NavLink } from 'react-router-dom';
import { ROUTES } from '@/shared/lib/routes';
import styles from './Sidebar.module.css';

const A = `${import.meta.env.BASE_URL}design`;

const NAV_ITEMS = [
  {
    to: ROUTES.dashboard,
    icon: `${A}/icon-home.svg`,
    iconWidth: 31,
    iconHeight: 31,
    label: 'Главная',
    end: true,
  },
  {
    to: ROUTES.runs,
    icon: `${A}/icon-history.svg`,
    iconWidth: 25,
    iconHeight: 25,
    label: 'Запуски',
    end: false,
  },
  {
    to: ROUTES.contentPlan,
    icon: `${A}/icon-calendar.svg`,
    iconWidth: 25,
    iconHeight: 28,
    label: 'Контент-план',
    end: true,
  },
];

export function Sidebar() {
  return (
    <aside className={styles.sidebar}>
      <div className={styles.brand}>
        <img className={styles.logo} src={`${A}/logo.svg`} alt="Пульс — робот публикаций" />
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
