import { useCallback, useEffect, useRef, useState } from 'react';
import logoUrl from '../assets/images/cinemor-logo.png';
import cx from '../utils/cx.js';
import { useAuth } from '../auth/AuthContext.jsx';
import { Link, useRouter } from '../router/router.jsx';
import CommandPalette, { useRecentPlaces } from './CommandPalette.jsx';
import { useTheme } from './ThemeContext.jsx';
import { useWorkspace } from './WorkspaceContext.jsx';
import {
  IconBriefcase,
  IconBuilding,
  IconChevronLeft,
  IconChevronRight,
  IconGear,
  IconLogOut,
  IconMoon,
  IconSun,
  IconOverview,
  IconProjects,
  IconSearch,
  IconShield,
  IconUserCog,
  IconUserPlus,
  IconUsers,
  IconWrench,
} from './ui/DashIcons.jsx';
import AccentPicker from './AccentPicker.jsx';
import styles from './Sidebar.module.css';

// The menu. To add a page: add a line here, a route in DashboardApp.jsx, and a page file.
export const NAV = [
  {
    section: 'Workspace',
    items: [
      { to: '/organization', label: 'Overview', icon: IconOverview },
      { to: '/organization/projects', label: 'All Projects', icon: IconProjects },
      { to: '/organization/employees', label: 'Employees', icon: IconUsers },
      { to: '/organization/team-leaders', label: 'Team Leaders', icon: IconShield },
      { to: '/organization/reviewers', label: 'Reviewers', icon: IconUserCog },
      { to: '/organization/job-roles', label: 'Job Roles', icon: IconBriefcase },
      { to: '/organization/clients', label: 'Clients', icon: IconBuilding },
      { to: '/organization/invitations', label: 'Invitations', icon: IconUserPlus },
      { to: '/organization/tools', label: 'Tools', icon: IconWrench },
    ],
  },
  { section: 'Account', items: [{ to: '/organization/settings', label: 'Settings', icon: IconGear }] },
];

/**
 * The dashboard's menu, in two parts:
 *   - the icon rail on the far left: the logo, every page as an icon (each has an aria-label, and a small tooltip
 *     shows its name on hover or keyboard focus), the Light / Dark button and the account (name, role, Settings,
 *     Log out). While the menu panel is tucked away, the rail also carries the search and a button to bring it back;
 *   - the menu panel beside it (dark frosted glass, in both themes): "Search or jump to…" (also Ctrl K / ⌘ K, which
 *     also lists the places opened last) and the pages with their labels. The « button tucks it away.
 * On phones the whole menu slides in as a drawer, always with the panel (see the media query at the bottom of the CSS).
 */
export default function Sidebar({ collapsed, onToggle, drawerOpen, nav = NAV, home = '/organization', settingsTo = '/organization/settings' }) {
  const { path } = useRouter();
  const asideRef = useRef(null);
  // The one tooltip for the rail's icons, for whichever has the mouse or the keyboard focus. It is a sibling of the
  // scrolling menus, not a child of them, so their scrollbars never clip it.
  const [tip, setTip] = useState(null); // { label, top, left } | null
  const showTip = (label) => (event) => {
    const target = event.currentTarget.getBoundingClientRect();
    const host = asideRef.current?.getBoundingClientRect();
    if (!host) return;
    setTip({ label, top: target.top - host.top + target.height / 2, left: target.right - host.left });
  };
  const hideTip = () => setTip(null);

  // pages in the menu are not "places" to continue; everything else opened in this dashboard is
  const menuPaths = nav.flatMap((g) => g.items.map((it) => it.to));
  const menuKey = menuPaths.join('|');
  const skip = useCallback((p) => menuKey.split('|').includes(p) || p.endsWith('/settings') || p.endsWith('/new'), [menuKey]);
  const { user } = useAuth();
  const recent = useRecentPlaces(home, skip, user ? String(user.id ?? user.email ?? '') || null : null);
  const [searching, setSearching] = useState(false);
  useEffect(() => {
    const onKey = (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setSearching((v) => !v);
      }
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);
  const mac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform || '');
  const searchTip = `Search  (${mac ? '⌘ K' : 'Ctrl K'})`;
  // an item may also stay highlighted on its sub-pages (`match`), e.g. My Projects on a project's own page
  const isCurrent = (item) => (item.match ? item.match(path) : path === item.to);

  return (
    <aside ref={asideRef} data-sidebar="" className={cx(styles.sidebar, collapsed && styles.collapsed, drawerOpen && styles.drawerOpen)} aria-label="Dashboard menu">
      {/* ---- the icon rail ---- */}
      <div className={styles.rail}>
        <Link to={home} className={styles.railLogo} aria-label="Cinemor AI, dashboard home" onMouseEnter={showTip('Home')} onMouseLeave={hideTip} onFocus={showTip('Home')} onBlur={hideTip}>
          <img src={logoUrl} width={34} height={34} alt="" />
        </Link>

        <div className={styles.railScroll}>
          {/* the search, only while the panel is tucked away (the panel has its own) */}
          <button type="button" data-tour="rail-search" className={cx(styles.railButton, styles.railOnly)} onClick={() => setSearching(true)} aria-label="Search or jump to" aria-keyshortcuts={mac ? 'Meta+K' : 'Control+K'} onMouseEnter={showTip(searchTip)} onMouseLeave={hideTip} onFocus={showTip(searchTip)} onBlur={hideTip}>
            <IconSearch width={18} height={18} aria-hidden="true" />
          </button>
          {/* every page as an icon, always: a quick way around, with the full menu in the panel beside it */}
          <nav className={styles.railNav} aria-label="Pages (icons)">
            {nav.map((group) => (
              <div key={group.section} className={styles.railGroup}>
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const current = isCurrent(item);
                  return (
                    <Link
                      key={item.to}
                      to={item.to}
                      data-tour={`rail:${item.to}`}
                      className={cx(styles.railButton, current && styles.railOn)}
                      aria-current={current ? 'page' : undefined}
                      aria-label={item.label}
                      onMouseEnter={showTip(item.label)}
                      onMouseLeave={hideTip}
                      onFocus={showTip(item.label)}
                      onBlur={hideTip}
                    >
                      <Icon width={18} height={18} aria-hidden="true" />
                    </Link>
                  );
                })}
              </div>
            ))}
          </nav>
          <button type="button" className={cx(styles.railButton, styles.railOnly)} onClick={onToggle} aria-label="Show the menu" aria-pressed={!collapsed} onMouseEnter={showTip('Show the menu')} onMouseLeave={hideTip} onFocus={showTip('Show the menu')} onBlur={hideTip}>
            <IconChevronRight width={18} height={18} aria-hidden="true" />
          </button>
        </div>

        <span className={styles.railSpacer} />
        <AccentPicker buttonClass={styles.railButton} menuClass={styles.menu} tip={showTip} hideTip={hideTip} />
        <ThemeToggle tip={showTip} hideTip={hideTip} />
        <UserMenu settingsTo={settingsTo} tip={showTip} hideTip={hideTip} />
      </div>

      {/* ---- the menu panel ---- */}
      <div className={styles.panel}>
        <div className={styles.panelHead}>
          <button type="button" className={styles.collapse} onClick={onToggle} aria-label="Hide the menu" aria-pressed={!collapsed}>
            <IconChevronLeft width={16} height={16} aria-hidden="true" />
          </button>
          <span className={styles.wordmark}>
            cinemor <em>ai</em>
          </span>
        </div>

        <button type="button" data-tour="search" className={styles.search} onClick={() => setSearching(true)} aria-label="Search or jump to" aria-keyshortcuts={mac ? 'Meta+K' : 'Control+K'}>
          <IconSearch width={16} height={16} aria-hidden="true" />
          <span className={styles.searchText}>Search or jump to…</span>
          <kbd className={styles.kbd}>{mac ? '⌘ K' : 'Ctrl K'}</kbd>
        </button>

        <nav className={styles.nav} aria-label="Dashboard pages">
          {nav.map((group) => (
            <div key={group.section} className={styles.group}>
              <p className={styles.section}>{group.section}</p>
              {group.items.map((item) => {
                const Icon = item.icon;
                const current = isCurrent(item);
                return (
                  <Link key={item.to} to={item.to} data-tour={`nav:${item.to}`} className={cx(styles.link, current && styles.active)} aria-current={current ? 'page' : undefined}>
                    <span className={styles.linkIcon} aria-hidden="true">
                      <Icon width={17} height={17} />
                    </span>
                    <span className={styles.linkText}>{item.label}</span>
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>
      </div>

      {/* one shared tooltip, positioned in JS */}
      {tip && (
        <span className={styles.railTip} style={{ top: tip.top, left: tip.left }} aria-hidden="true">
          {tip.label}
        </span>
      )}
      <CommandPalette open={searching} onClose={() => setSearching(false)} nav={nav} recent={recent} />
    </aside>
  );
}

// Closes a dropdown when you click outside it or press Esc.
function useDismiss(open, close, ref) {
  useEffect(() => {
    if (!open) return undefined;
    const onDown = (event) => !ref.current?.contains(event.target) && close();
    const onKey = (event) => event.key === 'Escape' && close();
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open, close, ref]);
}

// One button on the rail: shows the theme you are in (sun or moon) and switches to the other one.
function ThemeToggle({ tip, hideTip }) {
  const { theme, toggle } = useTheme();
  const light = theme === 'light';
  const label = light ? 'Switch to dark theme' : 'Switch to light theme';
  return (
    <button type="button" className={styles.railButton} onClick={toggle} aria-label={label} onMouseEnter={tip(light ? 'Light theme' : 'Dark theme')} onMouseLeave={hideTip} onFocus={tip(light ? 'Light theme' : 'Dark theme')} onBlur={hideTip}>
      <span key={theme} className={styles.themeIcon} aria-hidden="true">
        {light ? <IconSun width={18} height={18} /> : <IconMoon width={18} height={18} />}
      </span>
    </button>
  );
}

// The account: the avatar on the rail; its menu shows the name and role, with Settings and Log out.
function UserMenu({ settingsTo, tip, hideTip }) {
  const { displayName, initials, roleTitle, roleLabel } = useWorkspace();
  const { signOut } = useAuth();
  const { navigate } = useRouter();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useDismiss(open, () => setOpen(false), ref);

  return (
    <div className={styles.menuWrap} ref={ref}>
      <button
        type="button"
        className={styles.user}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => {
          hideTip();
          setOpen((v) => !v);
        }}
        aria-label={`Account menu for ${displayName}`}
        onMouseEnter={open ? undefined : tip(displayName)}
        onMouseLeave={hideTip}
      >
        <span className={styles.avatar} aria-hidden="true">
          {initials}
        </span>
      </button>
      {open && (
        <div className={styles.menu} role="menu">
          <div className={styles.menuHead}>
            <span className={styles.menuName}>{displayName}</span>
            <span className={styles.menuRole}>
              {roleTitle} · {roleLabel}
            </span>
          </div>
          {settingsTo && (
            <Link to={settingsTo} className={styles.menuItem} role="menuitem" onClick={() => setOpen(false)}>
              <IconGear width={18} height={18} />
              Settings
            </Link>
          )}
          <button
            type="button"
            className={styles.menuItem}
            role="menuitem"
            onClick={async () => {
              setOpen(false);
              await signOut();
              navigate('/');
            }}
          >
            <IconLogOut width={18} height={18} />
            Log out
          </button>
        </div>
      )}
    </div>
  );
}