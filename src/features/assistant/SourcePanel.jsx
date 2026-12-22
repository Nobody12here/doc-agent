import { useEffect, useRef } from 'react';
import { Link } from 'react-router';
import { X } from 'lucide-react';
import { langProps } from '../../lib/language.js';
import styles from './SourcePanel.module.css';

/** The cited passage, as our records hold it. Beside the answer on wide screens, over the page on small ones. */
export default function SourcePanel({ source, onClose }) {
  const dialog = useRef(null);
  const shown = source?.passage;

  // The browser moves focus in on open and back to the citation on close.
  useEffect(() => {
    const element = dialog.current;
    if (!source) element.close();
    else if (!element.open) {
      if (matchMedia('(min-width: 1024px)').matches) element.show();
      else element.showModal();
    }
  }, [source]);

  useEffect(() => {
    if (!source) return undefined;
    // A dialog beside the page does not close on Escape by itself.
    const closeOnEscape = (event) => { if (event.key === 'Escape') dialog.current.close(); };
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [source]);

  return (
    <dialog ref={dialog} className={styles.panel} aria-labelledby="source-title" onClose={onClose}>
      {shown && (
        <>
          <div className={styles.top}>
            <p>Source {source.number}</p>
            <button type="button" className="button secondary" onClick={() => dialog.current.close()}><X aria-hidden="true" /> Close</button>
          </div>
          <h2 id="source-title" {...langProps(shown.title)}>{shown.title}</h2>
          <p className={styles.meta}>
            {shown.source ? shown.publisher : `Sample document. ${shown.publisher}`}. Last updated{' '}
            <time dateTime={shown.reviewed}>{shown.reviewed}</time>.
          </p>
          <div className={styles.document} {...langProps(shown.text)}>
            <p><strong>{shown.heading}</strong></p>
            <mark>{shown.text}</mark>
          </div>
          <p className={styles.links}>
            <Link to={`/documents/${encodeURIComponent(shown.document_id)}`}>Read the whole document</Link>
            {shown.source && <a href={shown.source} rel="noopener noreferrer">Official page</a>}
          </p>
        </>
      )}
    </dialog>
  );
}
