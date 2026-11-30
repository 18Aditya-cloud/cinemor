import { useEffect, useRef, useState } from 'react';
import cx from '../utils/cx.js';
import { ACCENTS, useTheme } from './ThemeContext.jsx';
import { IconCheck } from './ui/DashIcons.jsx';
import styles from './AccentPicker.module.css';

/**
 * Appearance, on the sidebar's icon rail next to the light / dark switch: a small swatch of the colour in use.
 * A click opens a menu beside the rail with the theme (Dark / Light) and the accent colours, each with its name;
 * picking one recolours the whole dashboard (menu, buttons, links, the colour wash behind the glass) and is
 * remembered for next time. Esc or a click elsewhere closes it.
 *
 * The rail button and the menu's frame use the sidebar's own classes (passed in), so they match the account menu.
 */
export default function AccentPicker({ buttonClass, menuClass, tip, hideTip }) {
  const { accent, setAccent, theme, toggle } = useTheme();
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
  const label = `Appearance: ${current.label}`;

  return (
    <div ref={ref} className={styles.wrap} data-tour="appearance">
      <button
        type="button"
        className={buttonClass}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={label}
        onClick={() => {
          hideTip?.();
          setOpen((v) => !v);
        }}
        onMouseEnter={open ? undefined : tip?.('Appearance')}
        onMouseLeave={hideTip}
        onFocus={open ? undefined : tip?.('Appearance')}
        onBlur={hideTip}
      >
        <span className={styles.dot} style={{ '--c': current.swatch }} aria-hidden="true" />
      </button>

      {open && (
        <div className={cx(menuClass, styles.menu)} role="dialog" aria-label="Appearance">
          <p className={styles.heading}>Appearance</p>

          <p className={styles.label} id="cm-appearance-mode">
            Theme
          </p>
          <div className={styles.segment} role="radiogroup" aria-labelledby="cm-appearance-mode">
            {[
              { id: 'dark', label: 'Dark' },
              { id: 'light', label: 'Light' },
            ].map((mode) => (
              <button
                key={mode.id}
                type="button"
                role="radio"
                aria-checked={theme === mode.id}
                className={cx(styles.segItem, theme === mode.id && styles.segOn)}
                onClick={() => theme !== mode.id && toggle()}
              >
                {mode.label}
              </button>
            ))}
          </div>

          <p className={styles.label} id="cm-appearance-accent">
            Accent colour
          </p>
          <ul className={styles.list} role="radiogroup" aria-labelledby="cm-appearance-accent">
            {ACCENTS.map((item) => {
              const on = item.id === accent;
              return (
                <li key={item.id}>
                  <button type="button" role="radio" aria-checked={on} className={cx(styles.option, on && styles.optionOn)} onClick={() => setAccent(item.id)}>
                    <span className={styles.swatch} style={{ '--c': item.swatch }} aria-hidden="true" />
                    <span className={styles.name}>{item.label}</span>
                    {on && <IconCheck className={styles.check} width={16} height={16} aria-hidden="true" />}
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}