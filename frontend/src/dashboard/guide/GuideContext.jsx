import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { useAuth } from '../../auth/AuthContext.jsx';
import { useRouter } from '../../router/router.jsx';
import GuideDrawer from './GuideDrawer.jsx';
import TourOverlay from './TourOverlay.jsx';
import { ROLE_BY_HOME, articlesFor, toursFor } from './tours.js';

/**
 * The User Guide: guided tours and quick help, for every dashboard (it is mounted by DashboardLayout).
 *
 * - The welcome tour of the account type starts by itself the first time its dashboard home is opened. It can be
 *   skipped; the User Guide button then pulses with a note saying where to find it again.
 * - A page tour starts by itself the first time its page is opened, unless the person turned "Show a tour when
 *   I open a new page" off in the User Guide.
 * - Finished and skipped tours are remembered per account in this browser (localStorage), so a tour shows once.
 *   (Saving this on the server, so it is shared between devices, needs one field on the user: see tours.js.)
 */
const GuideContext = createContext({ openGuide: () => {}, pulse: false });
export const useGuide = () => useContext(GuideContext);

const storageKey = (uid) => `cm-guide:v1:${uid}`;
const EMPTY = { done: {}, skipped: {}, auto: true };
function load(uid) {
  if (!uid) return EMPTY;
  try {
    const saved = JSON.parse(window.localStorage.getItem(storageKey(uid)) || 'null');
    return saved && typeof saved === 'object' ? { ...EMPTY, ...saved } : EMPTY;
  } catch {
    return EMPTY;
  }
}
function save(uid, value) {
  if (!uid) return;
  try {
    window.localStorage.setItem(storageKey(uid), JSON.stringify(value));
  } catch {
    /* storage blocked: the guide still works, it just does not remember */
  }
}

const AUTO_DELAY = 900; // ms after a page opens before its tour starts (lets the page draw first)

export function GuideProvider({ home = '/organization', children }) {
  const role = ROLE_BY_HOME[home] || 'organization';
  const { user } = useAuth();
  const uid = user ? String(user.id ?? user.email ?? '') || null : null;
  const { path, navigate } = useRouter();

  const tours = useMemo(() => toursFor(role), [role]);
  const articles = useMemo(() => articlesFor(role), [role]);
  const welcome = tours.find((t) => t.kind === 'welcome') || null;
  const pageTour = tours.find((t) => t.kind === 'page' && t.match.test(path)) || null;

  const [progress, setProgress] = useState(() => load(uid));
  useEffect(() => setProgress(load(uid)), [uid]);
  const update = useCallback(
    (change) =>
      setProgress((current) => {
        const next = change(current);
        save(uid, next);
        return next;
      }),
    [uid],
  );

  const [active, setActive] = useState(null); // { tour, phase: 'intro' | 'steps' | 'finish' } | null
  const [drawer, setDrawer] = useState(false);
  const [notice, setNotice] = useState(null); // { title, body } shown under the User Guide button
  const [pending, setPending] = useState(null); // a tour to start once its page is open
  const tried = useRef(new Set()); // tours that found nothing to show on this visit (never retried in a loop)

  const seen = useCallback((tour) => Boolean(progress.done[tour.id] || progress.skipped[tour.id]), [progress]);

  const begin = useCallback((tour) => {
    setNotice(null);
    setActive({ tour, phase: tour.intro ? 'intro' : 'steps' });
  }, []);

  const start = useCallback(
    (id) => {
      const tour = tours.find((t) => t.id === id);
      if (!tour) return;
      setDrawer(false);
      if (tour.kind === 'welcome' && path !== tour.home) {
        setPending(tour.id);
        navigate(tour.home);
        return;
      }
      if (tour.kind === 'page' && !tour.match.test(path)) return;
      tried.current.delete(tour.id);
      begin(tour);
    },
    [tours, path, navigate, begin],
  );

  // a tour asked for on another page: start it once that page is open
  useEffect(() => {
    if (!pending) return undefined;
    const tour = tours.find((t) => t.id === pending);
    if (!tour || (tour.kind === 'welcome' && path !== tour.home)) return undefined;
    const timer = setTimeout(() => {
      setPending(null);
      begin(tour);
    }, AUTO_DELAY);
    return () => clearTimeout(timer);
  }, [pending, path, tours, begin]);

  // tours that start by themselves
  useEffect(() => {
    if (!uid || active || drawer || pending) return undefined;
    let tour = null;
    if (welcome && !seen(welcome) && path === welcome.home) tour = welcome;
    else if (progress.auto && pageTour && !seen(pageTour)) tour = pageTour;
    if (!tour || tried.current.has(tour.id)) return undefined;
    const timer = setTimeout(() => begin(tour), AUTO_DELAY);
    return () => clearTimeout(timer);
  }, [uid, active, drawer, pending, welcome, pageTour, path, progress.auto, seen, begin]);

  // leaving the page ends its tour (it was about that page)
  useEffect(() => {
    if (!active) return;
    const { tour } = active;
    if ((tour.kind === 'page' && !tour.match.test(path)) || (tour.kind === 'welcome' && path !== tour.home)) setActive(null);
  }, [path, active]);

  const activeRef = useRef(null);
  activeRef.current = active;

  const actions = useMemo(
    () => ({
      startSteps: () => setActive((a) => (a ? { ...a, phase: 'steps' } : a)),
      complete: () => {
        const a = activeRef.current;
        if (!a) return;
        update((p) => ({ ...p, done: { ...p.done, [a.tour.id]: true } }));
        setActive(a.tour.finish ? { ...a, phase: 'finish' } : null);
      },
      close: () => setActive(null),
      skip: () => {
        const a = activeRef.current;
        if (!a) return;
        update((p) => (p.done[a.tour.id] ? p : { ...p, skipped: { ...p.skipped, [a.tour.id]: true } }));
        if (a.tour.kind === 'welcome') setNotice({ title: 'Tour skipped', body: 'You can start it again anytime from User Guide.' });
        setActive(null);
      },
      // nothing of the tour is on the page (an empty page, or a phone layout): end it quietly
      nothingToShow: () => {
        const a = activeRef.current;
        if (a) tried.current.add(a.tour.id);
        setActive(null);
      },
      cta: (to) => {
        setActive(null);
        if (to) navigate(to);
      },
    }),
    [update, navigate],
  );
  const closeNotice = useCallback(() => setNotice(null), []);

  const value = useMemo(
    () => ({
      openGuide: () => {
        setNotice(null);
        setActive(null);
        setDrawer(true);
      },
      pulse: Boolean(notice),
    }),
    [notice],
  );

  return (
    <GuideContext.Provider value={value}>
      {children}
      {active && <TourOverlay key={`${active.tour.id}-${active.phase}`} active={active} actions={actions} />}
      {drawer && (
        <GuideDrawer
          tours={tours}
          articles={articles}
          path={path}
          pageTour={pageTour}
          progress={progress}
          onStart={start}
          onClose={() => setDrawer(false)}
          onAuto={(auto) => update((p) => ({ ...p, auto }))}
          onReset={() => {
            tried.current.clear();
            update((p) => ({ ...EMPTY, auto: p.auto }));
          }}
        />
      )}
      {notice && !active && !drawer && <GuideNotice notice={notice} onClose={closeNotice} />}
    </GuideContext.Provider>
  );
}

// The note under the User Guide button after a tour was skipped.
function GuideNotice({ notice, onClose }) {
  useEffect(() => {
    const timer = setTimeout(onClose, 9000);
    return () => clearTimeout(timer);
  }, [onClose]);
  return <TourOverlay.Notice notice={notice} onClose={onClose} />;
}