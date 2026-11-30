import cx from '../../utils/cx.js';
import { useGuide } from './GuideContext.jsx';
import g from './Guide.module.css';

/**
 * The User Guide button, at the top of every dashboard page (`compact`: the icon only, for the phone header).
 * It pulses gently after a tour was skipped, to show where the tour can be started again.
 */
export default function GuideButton({ compact = false }) {
  const { openGuide, pulse } = useGuide();
  return (
    <button
      type="button"
      data-tour="guide"
      className={cx(g.guideButton, compact && g.guideCompact, pulse && g.pulse)}
      onClick={openGuide}
      aria-label={compact ? 'User Guide' : undefined}
      aria-haspopup="dialog"
    >
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="12" cy="12" r="9.25" />
        <path d="M9.6 9.3a2.5 2.5 0 0 1 4.8 1c0 1.7-2.4 2.2-2.4 3.7" />
        <circle cx="12" cy="17.2" r="0.6" fill="currentColor" />
      </svg>
      {!compact && <span>User Guide</span>}
    </button>
  );
}