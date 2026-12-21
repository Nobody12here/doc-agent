import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';
import { langProps } from '../../lib/language.js';
import { PUBLISHER, sampleDocuments } from './sampleAnswers.js';
import styles from './SourcePanel.module.css';

/** The cited document. Beside the answer on wide screens, over the page on small ones. */
export default function SourcePanel({ source, onClose }) {
  const dialog = useRef(null);
  const shown = source && sampleDocuments[source.id];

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
          <p className={styles.meta}>Sample document. {PUBLISHER}. Last reviewed <time dateTime={shown.reviewed}>{shown.reviewed}</time></p>
          <div className={styles.document} {...langProps(shown.cited)}>
            <p><strong>{shown.section}</strong></p>
            <p>{shown.before}</p>
            <p><mark>{shown.cited}</mark></p>
            <p>{shown.after}</p>
          </div>
        </>
      )}
    </dialog>
  );
}
