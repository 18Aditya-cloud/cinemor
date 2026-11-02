import { useEffect, useRef, useState } from 'react';
import cx from '../utils/cx.js';
import { ACCENTS, useTheme } from './ThemeContext.jsx';
import { IconPalette } from './ui/DashIcons.jsx';
import styles from './AccentPicker.module.css';

/**
 * The colour button at the bottom-right of every dashboard: one click fans the palettes out in a quarter circle,
 * picking one recolours the whole dashboard (menu, buttons, links, the colour wash behind the glass) and is
 * remembered for next time. Esc or a click elsewhere folds it back.
 */
export default function AccentPicker() {
  const { accent, setAccent } = useTheme();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const onDown = (event) => !ref.current?.contains(event.target) && setOpen(false);
    const onKey = (event) => event.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const current = ACCENTS.find((a) => a.id === accent) || ACCENTS[0];
  const last = ACCENTS.length - 1;

  return (
    <div ref={ref} className={cx(styles.picker, open && styles.open)}>
      <div className={styles.fan} role="group" aria-label="Dashboard colour" aria-hidden={!open}>
        {ACCENTS.map((item, i) => {
          // spread from straight up (90°) to straight left (180°)
          const angle = (90 + (90 * i) / last) * (Math.PI / 180);
          return (
            <button
              key={item.id}
              type="button"
              tabIndex={open ? 0 : -1}
              className={cx(styles.swatch, item.id === accent && styles.on)}
              style={{
                '--c': item.swatch,
                '--x': `${Math.round(Math.cos(angle) * 108)}px`,
                '--y': `${Math.round(-Math.sin(angle) * 108)}px`,
                '--d': `${i * 35}ms`,
              }}
              aria-label={item.label}
              aria-pressed={item.id === accent}
              title={item.label}
              onClick={() => {
                setAccent(item.id);
                setOpen(false);
              }}
            />
          );
        })}
      </div>
      <button
        type="button"
        className={styles.trigger}
        style={{ '--c': current.swatch }}
        aria-expanded={open}
        aria-label="Change the colours"
        onClick={() => setOpen((v) => !v)}
      >
        <IconPalette width={20} height={20} />
        <span className={styles.tip} aria-hidden="true">
          Change the colours
        </span>
      </button>
    </div>
  );
}
