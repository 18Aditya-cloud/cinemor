import { useEffect, useRef } from 'react';
import logoUrl from '../../assets/images/cinemor-logo.png';
import usePrefersReducedMotion from '../../hooks/usePrefersReducedMotion.js';
import { Link } from '../../router/router.jsx';
import cx from '../../utils/cx.js';
import styles from './AuthCard.module.css';

/**
 * The glass card that holds the Log in / Sign up forms, with the two-way switch on top (mode="welcome" is the
 * same card without the switch, used by /choose-account), and the Cinemor logo in the page's corner. The card
 * stays put when you switch, so the highlight slides from one tab to the other. Change `shake` (a number)
 * to make the card shake, which the forms do when something is wrong.
 */
export default function AuthCard({ mode, shake = 0, children }) {
  const showTabs = mode === 'login' || mode === 'signup';
  const ref = useRef(null);
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    if (!shake || reduced || !ref.current?.animate) return;
    ref.current.animate(
      [
        { transform: 'translateX(0)' },
        { transform: 'translateX(-9px)' },
        { transform: 'translateX(8px)' },
        { transform: 'translateX(-6px)' },
        { transform: 'translateX(4px)' },
        { transform: 'translateX(0)' },
      ],
      { duration: 420, easing: 'ease-out' },
    );
  }, [shake, reduced]);

  return (
    <>
      {/* the logo sits in the page's top-left corner, outside the card */}
      <Link to="/" className={styles.logo} aria-label="Cinemor AI, home">
        <span className={styles.logoTile}>
          <img src={logoUrl} width={34} height={34} alt="" />
        </span>
        <span className={styles.logoText}>Cinemor AI</span>
      </Link>
      <div ref={ref} className={cx(styles.card, !showTabs && styles.plain)}>
        {showTabs && (
          <nav className={styles.tabs} data-active={mode} aria-label="Log in or sign up">
            <span className={styles.thumb} aria-hidden="true" />
            <Link to="/login" className={styles.tab} aria-current={mode === 'login' ? 'page' : undefined}>
              Log in
            </Link>
            <Link to="/signup" className={styles.tab} aria-current={mode === 'signup' ? 'page' : undefined}>
              Sign up
            </Link>
          </nav>
        )}
        {children}
      </div>
    </>
  );
}
