import { useRef } from 'react';
import usePrefersReducedMotion from '../../hooks/usePrefersReducedMotion.js';
import { Link } from '../../router/router.jsx';
import cx from '../../utils/cx.js';
import styles from './ProjectFolder.module.css';

/**
 * A project shown as a folder: a coloured back with a tab (the project's state), a few pages tucked inside (the
 * newest sketch on the front page, when there is one) and a frosted front holding the details (`children`).
 *
 * It answers the pointer: the folder leans a little toward it and a soft light follows it across the front, and on
 * hover or keyboard focus the front tips open and the pages slide up out of it. With `to` it is a link to the
 * project; without, it is an <article> (for cards that hold their own buttons).
 */
export default function ProjectFolder({ to, tone, label, cover, className, children, ...rest }) {
  const ref = useRef(null);
  const reduced = usePrefersReducedMotion();

  const onMove = (event) => {
    const el = ref.current;
    if (!el || reduced) return;
    const r = el.getBoundingClientRect();
    const x = (event.clientX - r.left) / r.width;
    const y = (event.clientY - r.top) / r.height;
    el.style.setProperty('--px', `${(x * 100).toFixed(1)}%`);
    el.style.setProperty('--py', `${(y * 100).toFixed(1)}%`);
    el.style.setProperty('--ry', `${((x - 0.5) * 6).toFixed(2)}deg`);
    el.style.setProperty('--rx', `${((0.5 - y) * 5).toFixed(2)}deg`);
  };
  const onLeave = () => {
    const el = ref.current;
    if (!el) return;
    el.style.setProperty('--ry', '0deg');
    el.style.setProperty('--rx', '0deg');
  };

  const Tag = to ? Link : 'article';
  return (
    <Tag ref={ref} {...(to ? { to } : {})} className={cx(styles.folder, className)} style={{ '--c': tone }} onPointerMove={onMove} onPointerLeave={onLeave} {...rest}>
      <span className={styles.back} aria-hidden="true" />
      <span className={styles.tab}>
        <i aria-hidden="true" />
        {label}
      </span>
      <span className={styles.sheets} aria-hidden="true">
        <i className={styles.sheet} />
        <i className={styles.sheet} />
        <i className={cx(styles.sheet, styles.sheetTop)}>{cover ? <img src={cover} alt="" /> : <span className={styles.lines} />}</i>
      </span>
      <div className={styles.front}>{children}</div>
    </Tag>
  );
}
