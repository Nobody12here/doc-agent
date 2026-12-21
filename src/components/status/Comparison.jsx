import { changedPart } from '../../lib/changedPart.js';
import styles from './Comparison.module.css';

/** The value before the request beside the requested value, with the difference marked. */
export default function Comparison({ from, to }) {
  const { before, removed, added, after } = changedPart(from, to);
  return (
    <dl className={styles.comparison}>
      <div><dt>Before the request</dt><dd>{before}{removed && <del>{removed}</del>}{after}</dd></div>
      <div><dt>Requested</dt><dd>{before}{added && <mark>{added}</mark>}{after}</dd></div>
    </dl>
  );
}
