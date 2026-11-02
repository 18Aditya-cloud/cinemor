import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import cx from '../../utils/cx.js';
import { IconCheck, IconChevronDown } from '../ui/DashIcons.jsx';
import { brandOf } from './modelBrands.js';
import q from './QuickCreate.module.css';
import p from './Picker.module.css';

/** A model maker's mark: their logo on a soft tile of their colour, or their initials. */
export function BrandMark({ brand, size = 32 }) {
  if (!brand) return null;
  return (
    <span className={cx(p.mark, brand.mono && p.markMono, !brand.path && p.markInitials)} style={{ '--brand': brand.color, width: size, height: size }} aria-hidden="true">
      {brand.path ? (
        <svg viewBox="0 0 24 24" width={Math.round(size * 0.56)} height={Math.round(size * 0.56)}>
          <path d={brand.path} fill="currentColor" fillRule={brand.evenodd ? 'evenodd' : undefined} />
        </svg>
      ) : (
        <b style={{ fontSize: Math.round(size * (brand.initials.length > 1 ? 0.34 : 0.42)) }}>{brand.initials}</b>
      )}
    </span>
  );
}

/**
 * One setting (icon, name, chosen value) that opens the app's own list of choices, in place of the browser's.
 * Models show their maker's logo and name. Keyboard: Enter, Space or the arrow keys open it; the arrows, Home and End
 * move; Enter picks; Esc or Tab closes. `onChange` gets the value as text, the same as a <select> gives.
 */
export default function Picker({ icon: Icon, label, value, options, onChange, disabled, wide }) {
  const id = useId();
  const listId = `${id}-list`;
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [pos, setPos] = useState(null);
  const button = useRef(null);
  const list = useRef(null);

  const currentIndex = options.findIndex((o) => String(o.value) === String(value));
  const current = options[currentIndex];
  const brand = brandOf(current?.value);
  const branded = options.some((o) => brandOf(o.value));

  const place = useCallback(() => {
    const el = button.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const below = window.innerHeight - r.bottom;
    const want = Math.min(360, options.length * (branded ? 54 : 42) + 14);
    const up = below < want + 16 && r.top > below;
    const width = Math.min(Math.max(r.width, branded ? 300 : 220), window.innerWidth - 24);
    const left = Math.min(r.left, window.innerWidth - width - 12);
    setPos({
      left,
      width,
      top: up ? undefined : r.bottom + 6,
      bottom: up ? window.innerHeight - r.top + 6 : undefined,
      maxHeight: Math.max(160, Math.min(360, (up ? r.top : below) - 20)),
    });
  }, [options.length, branded]);

  const close = useCallback((focusBack = true) => {
    setOpen(false);
    if (focusBack) button.current?.focus();
  }, []);

  const show = () => {
    if (disabled || !options.length) return;
    setActive(Math.max(0, currentIndex));
    place();
    setOpen(true);
  };

  const choose = (index) => {
    const option = options[index];
    if (!option) return;
    close();
    if (String(option.value) !== String(value)) onChange(String(option.value));
  };

  // follow the button while the page scrolls or resizes; close on a click elsewhere
  useEffect(() => {
    if (!open) return undefined;
    const onMove = () => place();
    const onDown = (event) => {
      if (button.current?.contains(event.target) || list.current?.contains(event.target)) return;
      close(false);
    };
    window.addEventListener('scroll', onMove, true);
    window.addEventListener('resize', onMove);
    document.addEventListener('mousedown', onDown);
    return () => {
      window.removeEventListener('scroll', onMove, true);
      window.removeEventListener('resize', onMove);
      document.removeEventListener('mousedown', onDown);
    };
  }, [open, place, close]);

  // the list takes the keyboard when it opens; the active choice stays in view
  useLayoutEffect(() => {
    if (open) list.current?.focus({ preventScroll: true });
  }, [open]);
  useLayoutEffect(() => {
    if (open) list.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: 'nearest' });
  }, [open, active]);

  const onButtonKey = (event) => {
    if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(event.key)) {
      event.preventDefault();
      show();
    }
  };
  const onListKey = (event) => {
    const last = options.length - 1;
    const moves = { ArrowDown: Math.min(last, active + 1), ArrowUp: Math.max(0, active - 1), Home: 0, End: last, PageDown: Math.min(last, active + 5), PageUp: Math.max(0, active - 5) };
    if (event.key in moves) {
      event.preventDefault();
      setActive(moves[event.key]);
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      choose(active);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      close();
    } else if (event.key === 'Tab') {
      close(false);
    } else if (event.key.length === 1 && /\S/.test(event.key)) {
      // jump to the next choice starting with that letter
      const k = event.key.toLowerCase();
      const order = [...options.keys()].map((i) => (active + 1 + i) % options.length);
      const hit = order.find((i) => String(options[i].label).toLowerCase().startsWith(k));
      if (hit !== undefined) setActive(hit);
    }
  };

  return (
    <div className={cx(q.rowc, wide && q.rowWide, p.row, open && p.rowOpen, disabled && p.rowOff)}>
      <button
        ref={button}
        type="button"
        className={p.trigger}
        onClick={() => (open ? close() : show())}
        onKeyDown={onButtonKey}
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        aria-labelledby={`${id}-label ${id}-value`}
      >
        {brand ? (
          <BrandMark brand={brand} size={34} />
        ) : (
          <span className={q.rowIcon} aria-hidden="true">
            <Icon width={18} height={18} />
          </span>
        )}
        <span className={q.rowText}>
          <span id={`${id}-label`} className={q.rowLabel}>
            {label}
          </span>
          <b id={`${id}-value`} className={q.rowValue}>
            {current ? current.label : '—'}
          </b>
        </span>
        {brand && <span className={p.maker}>{brand.name}</span>}
        <IconChevronDown width={16} height={16} className={cx(q.rowChev, p.chev, open && p.chevOpen)} aria-hidden="true" />
      </button>
      {open &&
        pos &&
        createPortal(
          <ul
            ref={list}
            id={listId}
            role="listbox"
            tabIndex={-1}
            aria-labelledby={`${id}-label`}
            aria-activedescendant={`${id}-o${active}`}
            className={cx(p.list, pos.bottom !== undefined && p.listUp)}
            style={{ left: pos.left, width: pos.width, top: pos.top, bottom: pos.bottom, maxHeight: pos.maxHeight }}
            onKeyDown={onListKey}
          >
            {options.map((o, i) => {
              const b = brandOf(o.value);
              const selected = i === currentIndex;
              return (
                <li
                  key={String(o.value)}
                  id={`${id}-o${i}`}
                  data-index={i}
                  role="option"
                  aria-selected={selected}
                  className={cx(p.option, i === active && p.active, selected && p.selected)}
                  onMouseEnter={() => setActive(i)}
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => choose(i)}
                >
                  {branded && (b ? <BrandMark brand={b} size={30} /> : <span className={p.markSpace} />)}
                  <span className={p.text}>
                    <span className={p.name}>{o.label}</span>
                    {b && <span className={p.sub}>{b.name}</span>}
                  </span>
                  {selected && <IconCheck width={16} height={16} className={p.check} aria-hidden="true" />}
                </li>
              );
            })}
          </ul>,
          document.body,
        )}
    </div>
  );
}