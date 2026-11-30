import { useEffect, useRef, useState } from 'react';
import { Link, useRouter } from '../router/router.jsx';
import cx from '../utils/cx.js';
import GuideButton from './guide/GuideButton.jsx';
import { GuideProvider } from './guide/GuideContext.jsx';
import Sidebar, { NAV } from './Sidebar.jsx';
import { useWorkspace } from './WorkspaceContext.jsx';
import logoUrl from '../assets/images/cinemor-logo.png';
import { IconMenu } from './ui/DashIcons.jsx';
import styles from './DashboardLayout.module.css';

const COLLAPSE_KEY = 'cm-sidebar-collapsed';
const readCollapsed = () => {
  try {
    const saved = window.localStorage.getItem(COLLAPSE_KEY);
    if (saved === '0') return false; // someone chose to show the menu panel
    if (saved === '1') return true; // someone tucked it away, leaving only the icon rail
    return false; // nobody has chosen yet: show the menu panel
  } catch {
    return false;
  }
};

/**
 * The frame around every dashboard page: the sidebar on the left (with the theme switch and the account at its
 * foot; there is no top bar) and the page itself.
 * The sidebar is an icon rail with the labelled menu panel beside it; the panel can be tucked away (the choice is
 * remembered), and on phones the whole menu slides in from the left as a drawer.
 */
export default function DashboardLayout({ children, nav, home, settingsTo }) {
  const { path } = useRouter();
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [drawer, setDrawer] = useState(false);
  const mainRef = useRef(null);
  const shownPath = useRef(path); // the page we last moved focus for

  const toggleCollapsed = () =>
    setCollapsed((value) => {
      try {
        window.localStorage.setItem(COLLAPSE_KEY, value ? '0' : '1');
      } catch {
        /* ignore */
      }
      return !value;
    });

  // A new page: close the phone menu, and move the keyboard focus to the page content.
  // (Compared with the last path, not a "first time" flag, so it also behaves in React's development
  // double-run and nothing grabs the focus when the dashboard first opens.)
  useEffect(() => {
    if (shownPath.current === path) return;
    shownPath.current = path;
    setDrawer(false);
    mainRef.current?.focus({ preventScroll: true });
  }, [path]);

  // Esc closes the phone menu
  useEffect(() => {
    if (!drawer) return undefined;
    const onKey = (event) => event.key === 'Escape' && setDrawer(false);
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [drawer]);

  return (
    <GuideProvider home={home || '/organization'}>
    <div className={cx(styles.shell, collapsed && styles.collapsed)}>
      <a className={styles.skip} href="#dash-main" onClick={(e) => { e.preventDefault(); mainRef.current?.focus(); }}>
        Skip to content
      </a>
      <Sidebar collapsed={collapsed} onToggle={toggleCollapsed} drawerOpen={drawer} nav={nav} home={home} settingsTo={settingsTo} />
      {drawer && <button type="button" className={styles.scrim} aria-label="Close menu" onClick={() => setDrawer(false)} />}
      <div className={styles.column}>
        {/* phones only: the menu button (the sidebar is a drawer there) */}
        <div className={styles.phoneTop}>
          <button type="button" className={styles.menuButton} onClick={() => setDrawer(true)} aria-label="Open menu">
            <IconMenu width={20} height={20} />
          </button>
          <img className={styles.phoneLogo} src={logoUrl} width={26} height={26} alt="" />
          <GuideButton compact />
        </div>
        <TopBar nav={nav || NAV} path={path} />
        <main id="dash-main" ref={mainRef} tabIndex={-1} className={styles.main}>
          {children}
        </main>
      </div>
    </div>
    </GuideProvider>
  );
}

/**
 * The bar across the top of the page: where you are (the menu section and the page) on the left, and whose
 * workspace this is on the right, with the User Guide button beside it.
 */
function TopBar({ nav = [], path }) {
  const { organizationName, displayName, roleLabel } = useWorkspace();
  let here = null;
  for (const group of nav) {
    for (const item of group.items) {
      const current = item.match ? item.match(path) : path === item.to;
      if (current || (!here && path.startsWith(`${item.to}/`))) here = { group, item, exact: path === item.to };
      if (current) break;
    }
  }
  const name = organizationName && organizationName !== 'Your Organization' ? organizationName : displayName;
  const initials =
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((word) => word[0].toUpperCase())
      .join('') || '?';

  return (
    <header className={styles.topbar}>
      <nav className={styles.crumbs} aria-label="You are here">
        {here ? (
          <>
            <span>{here.group.section}</span>
            <span className={styles.crumbSep} aria-hidden="true">
              /
            </span>
            {here.exact ? (
              <span className={styles.crumbNow} aria-current="page">
                {here.item.label}
              </span>
            ) : (
              <Link to={here.item.to} className={styles.crumbLink}>
                {here.item.label}
              </Link>
            )}
          </>
        ) : null}
      </nav>
      <div className={styles.topRight}>
        <GuideButton />
        <div className={styles.workspace}>
          <span className={styles.wsAvatar} aria-hidden="true">
            {initials}
          </span>
          <span className={styles.wsName}>{name}</span>
          {roleLabel && <span className={styles.wsRole}>{roleLabel}</span>}
        </div>
      </div>
    </header>
  );
}