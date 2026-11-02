import anchor from '../assets/wall/anchor.webp';
import boxerFace from '../assets/wall/boxer-face.webp';
import boxerGloves from '../assets/wall/boxer-gloves.webp';
import boxerRing from '../assets/wall/boxer-ring.webp';
import boxerWraps from '../assets/wall/boxer-wraps.webp';
import kingAnime from '../assets/wall/king-anime.webp';
import kingDark from '../assets/wall/king-dark.webp';
import lionChase from '../assets/wall/lion-chase.webp';
import lionRoar from '../assets/wall/lion-roar.webp';
import palace from '../assets/wall/palace.webp';
import styles from './AuthBackdrop.module.css';

// seven tilted columns of frames made with Cinemor (picture, height in px); every other column starts higher
const COLUMNS = [
  [[kingDark, 300], [lionChase, 180], [anchor, 260], [palace, 200], [boxerRing, 240]],
  [[boxerFace, 240], [palace, 180], [kingAnime, 300], [lionRoar, 220], [anchor, 200]],
  [[lionRoar, 260], [boxerRing, 200], [kingDark, 280], [anchor, 180], [lionChase, 240]],
  [[anchor, 220], [kingAnime, 280], [lionChase, 200], [boxerGloves, 240], [palace, 200]],
  [[palace, 200], [boxerWraps, 260], [lionRoar, 240], [kingDark, 220], [boxerFace, 240]],
  [[kingAnime, 280], [lionChase, 200], [boxerFace, 240], [palace, 220], [lionRoar, 200]],
  [[boxerGloves, 240], [kingDark, 260], [palace, 200], [anchor, 240], [kingAnime, 260]],
];

/**
 * The backdrop behind Log in / Sign up and the other account pages: a tilted wall of frames made with Cinemor,
 * dimmed and softened in the middle so the glass card on top stays easy to read.
 */
export default function AuthBackdrop() {
  return (
    <div className={styles.layer} aria-hidden="true">
      <div className={styles.wall}>
        {COLUMNS.map((column, i) => (
          <div key={i} className={styles.column}>
            {column.map(([src, height], j) => (
              <img key={j} src={src} alt="" style={{ height }} loading={i < 5 ? 'eager' : 'lazy'} decoding="async" />
            ))}
          </div>
        ))}
      </div>
      <div className={styles.shade} />
    </div>
  );
}
