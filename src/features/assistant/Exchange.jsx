import { ChevronDown, FileText, Info } from 'lucide-react';
import Comparison from '../../components/status/Comparison.jsx';
import StatusStamp from '../../components/status/StatusStamp.jsx';
import { langProps } from '../../lib/language.js';
import { sampleDocuments } from './sampleAnswers.js';
import styles from './Exchange.module.css';

function Citations({ cites = [], documentIds, onOpenSource }) {
  // The no-break space keeps the tag on the same line as the last word.
  return cites.map((id) => {
    const number = documentIds.indexOf(id) + 1;
    return (
      <span key={id}>
        {'\u00A0'}
        <button type="button" className={styles.cite} dir="ltr" aria-label={`Open source ${number}`} onClick={() => onOpenSource(id, number)}>
          [{number}]
        </button>
      </span>
    );
  });
}

function Answer({ answer, onOpenSource }) {
  const documentIds = [...new Set(answer.blocks.flatMap((block) => block.cites ?? []))];

  return (
    <>
      <div className={styles.body}>
        {answer.blocks.map((block) => {
          const text = block.text ?? block.items.join(' ');
          const cites = <Citations cites={block.cites} documentIds={documentIds} onOpenSource={onOpenSource} />;
          if (block.text) return <p key={text} {...langProps(text)}>{block.text}{cites}</p>;
          return (
            <ul key={text} {...langProps(text)}>
              {block.items.map((item, index) => (
                <li key={item}>{item}{index === block.items.length - 1 && cites}</li>
              ))}
            </ul>
          );
        })}
      </div>

      {answer.request && (
        <div className={styles.request}>
          <div className={styles.requestTop}>
            <span className="reference">{answer.request.reference}</span>
            <StatusStamp status={answer.request.status} />
          </div>
          <Comparison from={answer.request.from} to={answer.request.to} />
        </div>
      )}

      {documentIds.length > 0 && (
        <section className={styles.sources} aria-label="Sources">
          {documentIds.map((id, index) => (
            <button key={id} type="button" onClick={() => onOpenSource(id, index + 1)}>
              <FileText aria-hidden="true" />
              <span>
                <span className={styles.sourceTitle} {...langProps(sampleDocuments[id].title)}>{sampleDocuments[id].title}</span>
                <span className={styles.sourceMeta}>Source {index + 1}. Sample document.</span>
              </span>
            </button>
          ))}
        </section>
      )}

      <details className={styles.activity}>
        <summary>What the assistant did <ChevronDown aria-hidden="true" /></summary>
        <ol>{answer.activity.map((step) => <li key={step}>{step}</li>)}</ol>
      </details>
    </>
  );
}

/** One question and its reply. Without an `answer`, it says plainly that the preview cannot reply. */
export default function Exchange({ question, answer, onOpenSource }) {
  return (
    <>
      <div className={`brand-block ${styles.citizen}`}>
        <span className="visually-hidden">You asked: </span>
        <p {...langProps(question)}>{question}</p>
      </div>
      <p className={styles.who}>Sahulat Agent {answer && <span>Sample answer</span>}</p>
      {answer ? <Answer answer={answer} onOpenSource={onOpenSource} /> : (
        <p className={styles.notice}>
          <Info aria-hidden="true" />
          <span>
            The assistant is not connected yet, so it cannot answer your own questions. You can try one of the sample
            questions on this page.
          </span>
        </p>
      )}
    </>
  );
}
