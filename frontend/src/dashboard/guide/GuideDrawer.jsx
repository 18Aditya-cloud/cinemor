import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { SITE } from '../../config/site.js';
import cx from '../../utils/cx.js';
import g from './Guide.module.css';

/**
 * The User Guide panel (from the User Guide button at the top of every dashboard): the tours of this account type,
 * with the one for the page you are on first, short answers to common questions, and the guide's settings.
 */
export default function GuideDrawer({ tours, articles, pageTour, progress, onStart, onClose, onAuto, onReset }) {
  const titleId = useId();
  const [query, setQuery] = useState('');
  const closeRef = useRef(null);

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (event) => event.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  const q = query.trim().toLowerCase();
  const matches = (...texts) => !q || texts.some((t) => String(t || '').toLowerCase().includes(q));
  const isDone = (t) => Boolean(progress.done[t.id]);
  const doneCount = tours.filter(isDone).length;
  const ordered = [...tours].sort((a, b) => (a.kind === b.kind ? 0 : a.kind === 'welcome' ? -1 : 1));
  const shownTours = ordered.filter((t) => t !== pageTour && matches(t.title, t.description, t.where));
  const shownArticles = articles.filter((a) => matches(a.title, a.body));
  const showPage = pageTour && matches(pageTour.title, pageTour.description);

  return createPortal(
    <div className={g.layer}>
      <button type="button" className={cx(g.scrim, g.fadeIn)} aria-label="Close User Guide" tabIndex={-1} onClick={onClose} />
      <aside className={cx(g.drawer, g.slideIn)} role="dialog" aria-modal="true" aria-labelledby={titleId}>
        <header className={g.drawerHead}>
          <div className={g.drawerTitleRow}>
            <h2 id={titleId} className={g.drawerTitle}>
              User Guide
            </h2>
            <button ref={closeRef} type="button" className={g.iconButton} onClick={onClose} aria-label="Close User Guide">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
                <path d="M6 6l12 12M18 6L6 18" />
              </svg>
            </button>
          </div>
          <label className={g.searchBox}>
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <circle cx="11" cy="11" r="7" />
              <path d="M20 20l-3.5-3.5" />
            </svg>
            <span className={g.srOnly}>Search the guide</span>
            <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search, e.g. download the film" />
          </label>
          <div className={g.progressRow}>
            <span>Your tours</span>
            <span>
              {doneCount} of {tours.length} done
            </span>
          </div>
          <div className={g.progressBar} role="progressbar" aria-label="Tours done" aria-valuemin={0} aria-valuemax={tours.length} aria-valuenow={doneCount}>
            <span style={{ width: `${tours.length ? (doneCount / tours.length) * 100 : 0}%` }} />
          </div>
        </header>

        <div className={g.drawerBody}>
          {showPage && (
            <section aria-labelledby={`${titleId}-page`}>
              <h3 id={`${titleId}-page`} className={g.groupTitle}>
                On this page
              </h3>
              <TourRow tour={pageTour} done={isDone(pageTour)} here onStart={onStart} highlight />
            </section>
          )}

          {shownTours.length > 0 && (
            <section aria-labelledby={`${titleId}-tours`}>
              <h3 id={`${titleId}-tours`} className={g.groupTitle}>
                Guided tours
              </h3>
              <ul className={g.rows}>
                {shownTours.map((t) => (
                  <li key={t.id}>
                    <TourRow tour={t} done={isDone(t)} here={t.kind === 'welcome'} onStart={onStart} />
                  </li>
                ))}
              </ul>
            </section>
          )}

          {shownArticles.length > 0 && (
            <section aria-labelledby={`${titleId}-help`}>
              <h3 id={`${titleId}-help`} className={g.groupTitle}>
                Quick answers
              </h3>
              <div className={g.faq}>
                {shownArticles.map((a) => (
                  <details key={a.title} className={g.faqItem}>
                    <summary>{a.title}</summary>
                    <p>{a.body}</p>
                  </details>
                ))}
              </div>
            </section>
          )}

          {!showPage && shownTours.length === 0 && shownArticles.length === 0 && <p className={g.empty}>Nothing matches “{query}”.</p>}
        </div>

        <footer className={g.drawerFoot}>
          <label className={g.toggle}>
            <input type="checkbox" checked={progress.auto} onChange={(e) => onAuto(e.target.checked)} />
            <span>Show a tour when I open a new page</span>
          </label>
          <div className={g.footLinks}>
            <button type="button" className={g.link} onClick={onReset}>
              Show all tours again
            </button>
            {SITE.contactEmail && (
              <a className={g.link} href={`mailto:${SITE.contactEmail}`}>
                Contact support
              </a>
            )}
          </div>
        </footer>
      </aside>
    </div>,
    document.body,
  );
}

function TourRow({ tour, done, here, onStart, highlight }) {
  return (
    <div className={cx(g.row, highlight && g.rowHighlight)}>
      <div className={g.rowText}>
        <span className={g.rowTitle}>
          {tour.title}
          {done && <span className={g.doneTag}>Done</span>}
        </span>
        <span className={g.rowDesc}>{tour.description}</span>
        <span className={g.rowMeta}>
          {tour.steps.filter((st) => st.target !== 'stage-bar').length} steps{!here && tour.where ? ` · starts on ${tour.where}` : ''}
        </span>
      </div>
      {here && (
        <button type="button" className={cx(done ? g.secondary : g.primary, g.small)} onClick={() => onStart(tour.id)}>
          {done ? 'Replay' : 'Start'}
        </button>
      )}
    </div>
  );
}