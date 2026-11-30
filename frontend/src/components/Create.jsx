import { HERO } from '../data/content.js';
import GlowButton from './GlowButton.jsx';
import { Sparkle } from './Icons.jsx';
import styles from './Create.module.css';

/**
 * The "Create your story" button shown under the hero, in the Log in button's colours (Create.module.css).
 * It only reports the click through `onClick`. What happens next (open login,
 * go to the studio, call the API) is decided by the parent, so this file
 * never needs to change when the backend is connected.
 */
export default function Create({ children = HERO.cta, onClick, className, ...rest }) {
  return (
    <GlowButton size="lg" icon={<Sparkle width={20} height={20} />} onClick={onClick} className={className ? `${styles.cta} ${className}` : styles.cta} {...rest}>
      {children}
    </GlowButton>
  );
}