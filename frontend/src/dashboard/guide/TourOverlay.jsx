import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import cx from '../../utils/cx.js';
import g from './Guide.module.css';

/**
 * A running tour, drawn over the page:
 *   intro   a welcome card in the middle (Start the tour / Skip for now)
 *   steps   the page dims, one element stays lit with a ring around it, and a card beside it explains it
 *           (Step 2 of 8, Back, Next / Finish, Skip tour; arrow keys and Esc work too)
 *   finish  a closing card, with the next thing to do
 * The lit element is found by its data-tour name (tours.js) and followed as the page scrolls or resizes.
 */

const FIND_FOR = 5000; // ms to wait for the page to show at least one element of the tour
const SETTLE = 450; // ms more, so parts of the page that arrive a moment later are included
const PAD = 8; // px of room around the lit element
const GAP = 16; // px between the element and the card
const EDGE = 12; // px kept free at the window's edges

/** The visible element named `name` ('a|b': a, else b; a sidebar link falls back to its icon on the rail). */
export function findTarget(name) {
  const names = name.split('|').flatMap((n) => (n.startsWith('nav:') ? [n, `rail:${n.slice(4)}`] : [n]));
  for (const n of names) {
    for (const el of document.querySelectorAll(`[data-tour="${CSS.escape(n)}"]`)) {
      const r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2 || r.right <= 0 || r.left >= viewW()) continue;
      const style = window.getComputedStyle(el);
      if (style.visibility === 'hidden' || style.display === 'none') continue;
      return el;
    }
  }
  return null;
}

const portal = (node) => createPortal(node, document.body);
// the visible window, without the scrollbar
const viewW = () => document.documentElement.clientWidth || window.innerWidth;
const viewH = () => document.documentElement.clientHeight || window.innerHeight;

export default function TourOverlay({ active, actions }) {
  const { tour, phase } = active;
  if (phase === 'intro') return portal(<Intro tour={tour} actions={actions} />);
  if (phase === 'finish') return portal(<Finish tour={tour} actions={actions} />);
  return portal(<Steps tour={tour} actions={actions} />);
}

/* ------------------------------------------------------------------ the cards in the middle */
function useEscape(handler) {
  useEffect(() => {
    const onKey = (event) => event.key === 'Escape' && handler();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [handler]);
}

function Centered({ labelledBy, children }) {
  const ref = useRef(null);
  useEffect(() => {
    ref.current?.querySelector('button')?.focus();
  }, []);
  return (
    <div className={g.layer}>
      <div className={cx(g.dim, g.fadeIn)} />
      <div ref={ref} className={cx(g.modal, g.popIn)} role="dialog" aria-modal="true" aria-labelledby={labelledBy}>
        {children}
      </div>
    </div>
  );
}

function Intro({ tour, actions }) {
  const id = useId();
  useEscape(actions.skip);
  return (
    <Centered labelledBy={id}>
      <span className={g.badge} aria-hidden="true">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9z" />
          <path d="M19 15l.8 1.9L21.7 18l-1.9.8L19 20.7l-.8-1.9L16.3 18l1.9-.8z" />
        </svg>
      </span>
      <h2 id={id} className={g.modalTitle}>
        {tour.intro.title}
      </h2>
      <p className={g.modalBody}>{tour.intro.body}</p>
      <p className={g.modalMeta}>
        A few short steps · about a minute · you can skip anytime
      </p>
      <div className={g.modalActions}>
        <button type="button" className={g.primary} onClick={actions.startSteps}>
          Start the tour
        </button>
        <button type="button" className={g.secondary} onClick={actions.skip}>
          Skip for now
        </button>
      </div>
    </Centered>
  );
}

function Finish({ tour, actions }) {
  const id = useId();
  const close = useCallback(() => actions.close(), [actions]);
  useEscape(close);
  const { title, body, cta } = tour.finish;
  return (
    <Centered labelledBy={id}>
      <span className={cx(g.badge, g.badgeDone)} aria-hidden="true">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 12.5l4.5 4.5L19 7.5" />
        </svg>
      </span>
      <h2 id={id} className={g.modalTitle}>
        {title}
      </h2>
      <p className={g.modalBody}>{body}</p>
      <div className={g.modalActions}>
        {cta ? (
          <>
            <button type="button" className={g.primary} onClick={() => actions.cta(cta.to)}>
              {cta.label}
            </button>
            <button type="button" className={g.secondary} onClick={close}>
              Explore on my own
            </button>
          </>
        ) : (
          <button type="button" className={g.primary} onClick={close}>
            Done
          </button>
        )}
      </div>
    </Centered>
  );
}

/* ------------------------------------------------------------------ the steps */
function Steps({ tour, actions }) {
  const titleId = useId();
  const [steps, setSteps] = useState(null); // the steps whose element is on this page
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState(null);
  const [cardSize, setCardSize] = useState({ w: 340, h: 210 });
  const cardRef = useRef(null);
  const actionsRef = useRef(actions);
  actionsRef.current = actions;

  // which steps this page can show (waits for the page to draw; nothing at all = end quietly)
  useEffect(() => {
    let settleTimer = 0;
    const began = Date.now();
    const pick = () => tour.steps.filter((s) => findTarget(s.target));
    const poll = setInterval(() => {
      if (pick().length) {
        clearInterval(poll);
        settleTimer = setTimeout(() => {
          const found = pick();
          if (found.length) setSteps(found);
          else actionsRef.current.nothingToShow();
        }, SETTLE);
      } else if (Date.now() - began > FIND_FOR) {
        clearInterval(poll);
        actionsRef.current.nothingToShow();
      }
    }, 150);
    return () => {
      clearInterval(poll);
      clearTimeout(settleTimer);
    };
  }, [tour]);

  const step = steps ? steps[index] : null;
  const last = steps ? index === steps.length - 1 : false;
  const next = useCallback(() => (last ? actions.complete() : setIndex((i) => i + 1)), [last, actions]);
  const back = useCallback(() => setIndex((i) => Math.max(0, i - 1)), []);

  // follow the lit element (it can move: scrolling, resizing, the page still loading); gone for a while = skip it
  useEffect(() => {
    if (!step) return undefined;
    let frame = 0;
    let missingSince = 0;
    let scrolled = false;
    const tick = () => {
      const el = findTarget(step.target);
      if (el) {
        missingSince = 0;
        const r = el.getBoundingClientRect();
        if (!scrolled) {
          scrolled = true;
          if (r.top < 72 || r.bottom > viewH() - 24) {
            el.scrollIntoView({ block: r.height > viewH() * 0.6 ? 'start' : 'center', behavior: 'smooth' });
          }
        }
        setRect((old) =>
          old && Math.abs(old.top - r.top) < 0.5 && Math.abs(old.left - r.left) < 0.5 && Math.abs(old.width - r.width) < 0.5 && Math.abs(old.height - r.height) < 0.5
            ? old
            : { top: r.top, left: r.left, width: r.width, height: r.height },
        );
      } else if (!missingSince) {
        missingSince = Date.now();
      } else if (Date.now() - missingSince > 1200) {
        next();
        return;
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [step, next]);

  // the card's real size, for placing it
  useLayoutEffect(() => {
    const el = cardRef.current;
    if (!el) return;
    const { width, height } = el.getBoundingClientRect();
    setCardSize((old) => (Math.abs(old.w - width) < 1 && Math.abs(old.h - height) < 1 ? old : { w: width, h: height }));
  }, [step, rect]);

  // the keyboard focus goes to the card at every step, for keyboard and screen-reader users
  useEffect(() => {
    if (step) cardRef.current?.focus({ preventScroll: true });
  }, [step]);

  // Esc skips, the arrow keys move between steps
  useEffect(() => {
    const onKey = (event) => {
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(event.target?.tagName || '') || event.target?.isContentEditable;
      if (event.key === 'Escape') actions.skip();
      else if (!typing && event.key === 'ArrowRight' && steps) next();
      else if (!typing && event.key === 'ArrowLeft' && steps) back();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [actions, next, back, steps]);

  if (!step || !rect) return null;

  const spot = {
    top: rect.top - PAD,
    left: rect.left - PAD,
    width: rect.width + PAD * 2,
    height: rect.height + PAD * 2,
  };
  const pos = placeCard(spot, cardSize, step.place);

  return (
    <div className={g.layer}>
      {/* the page stays visible but cannot be clicked during the tour */}
      <div className={g.blocker} aria-hidden="true" />
      <div className={g.spot} style={spot} aria-hidden="true" />
      <div
        ref={cardRef}
        key={step.target}
        className={cx(g.card, pos.sheet && g.sheet, g.popIn)}
        style={pos.sheet ? undefined : { top: pos.top, left: pos.left }}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
      >
        <div className={g.cardTop}>
          <span className={g.count}>
            Step {index + 1} of {steps.length}
          </span>
          <button type="button" className={g.link} onClick={actions.skip}>
            Skip tour
          </button>
        </div>
        <h2 id={titleId} className={g.cardTitle}>
          {step.title}
        </h2>
        <p className={g.cardBody}>{step.body}</p>
        <div className={g.cardFoot}>
          <span className={g.dots} aria-hidden="true">
            {steps.map((s, i) => (
              <i key={s.target} className={cx(g.dot, i < index && g.dotPast, i === index && g.dotNow)} />
            ))}
          </span>
          <span className={g.cardButtons}>
            {index > 0 && (
              <button type="button" className={cx(g.secondary, g.small)} onClick={back}>
                Back
              </button>
            )}
            <button type="button" className={cx(g.primary, g.small)} onClick={next}>
              {last ? 'Finish' : 'Next'}
            </button>
          </span>
        </div>
      </div>
    </div>
  );
}

/**
 * Where the card goes: on the preferred side of the element if it fits, else the side with the most room; kept
 * inside the window. On a narrow screen (or when no side fits) it sits at the bottom like a sheet.
 */
function placeCard(spot, size, preferred) {
  const vw = viewW();
  const vh = viewH();
  if (vw < 640) return { sheet: true };
  const w = Math.min(size.w, vw - EDGE * 2);
  const h = size.h;
  const room = {
    right: vw - (spot.left + spot.width) - GAP - EDGE,
    left: spot.left - GAP - EDGE,
    bottom: vh - (spot.top + spot.height) - GAP - EDGE,
    top: spot.top - GAP - EDGE,
  };
  const fits = (side) => (side === 'left' || side === 'right' ? room[side] >= w : room[side] >= h);
  const order = [preferred, ...Object.keys(room).sort((a, b) => room[b] - room[a])].filter(Boolean);
  const side = order.find(fits);
  if (!side) return { sheet: true };
  const clamp = (v, min, max) => Math.max(min, Math.min(v, max));
  if (side === 'right' || side === 'left') {
    return {
      left: side === 'right' ? spot.left + spot.width + GAP : spot.left - GAP - w,
      top: clamp(spot.top, EDGE, vh - h - EDGE),
    };
  }
  return {
    top: side === 'bottom' ? spot.top + spot.height + GAP : spot.top - GAP - h,
    left: clamp(spot.left + spot.width / 2 - w / 2, EDGE, vw - w - EDGE),
  };
}

/* ------------------------------------------------------------------ the note under the User Guide button */
function Notice({ notice, onClose }) {
  const [pos, setPos] = useState(null);
  useLayoutEffect(() => {
    const place = () => {
      const el = findTarget('guide');
      if (!el) return setPos({ top: 84, right: 24 });
      const r = el.getBoundingClientRect();
      return setPos({ top: r.bottom + 12, right: Math.max(EDGE, viewW() - r.right) });
    };
    place();
    window.addEventListener('resize', place);
    return () => window.removeEventListener('resize', place);
  }, []);
  if (!pos) return null;
  return portal(
    <div className={cx(g.notice, g.popIn)} style={pos} role="status">
      <p className={g.noticeTitle}>{notice.title}</p>
      <p className={g.noticeBody}>{notice.body}</p>
      <button type="button" className={cx(g.secondary, g.small)} onClick={onClose}>
        Got it
      </button>
    </div>,
  );
}
TourOverlay.Notice = Notice;