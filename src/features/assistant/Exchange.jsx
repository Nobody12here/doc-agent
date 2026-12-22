import { ChevronDown, FileText, Info } from 'lucide-react';
import Comparison from '../../components/status/Comparison.jsx';
import StatusStamp from '../../components/status/StatusStamp.jsx';
import { langProps } from '../../lib/language.js';
import styles from './Exchange.module.css';

function Citations({ cites = [], order, onOpen }) {
  // The no-break space keeps the tag on the same line as the last word.
  return cites.map((id) => {
    const number = order.indexOf(id) + 1;
    return (
      <span key={id}>
        {'\u00A0'}
        <button type="button" className={styles.cite} dir="ltr" aria-label={`Open source ${number}`} onClick={() => onOpen(id)}>
          [{number}]
        </button>
      </span>
    );
  });
}

function Answer({ answer, onOpenSource }) {
  const order = answer.sources.map(({ passage_id: id }) => id);
  const open = (id) => onOpenSource(answer.sources[order.indexOf(id)], order.indexOf(id) + 1);

  return (
    <>
      <div className={styles.body}>
        {answer.blocks.map((block) => {
          const text = block.text ?? block.items.join(' ');
          const cites = <Citations cites={block.cites} order={order} onOpen={open} />;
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

      {answer.sources.length > 0 && (
        <section className={styles.sources} aria-label="Sources">
          {answer.sources.map((passage, index) => (
            <button key={passage.passage_id} type="button" onClick={() => onOpenSource(passage, index + 1)}>
              <FileText aria-hidden="true" />
              <span>
                <span className={styles.sourceTitle} {...langProps(passage.title)}>{passage.title}</span>
                <span className={styles.sourceMeta}>
                  Source {index + 1}. {passage.heading}. {passage.source ? 'Unofficial copy of a public page.' : 'Sample document.'}
                </span>
              </span>
            </button>
          ))}
        </section>
      )}
    </>
  );
}

function Activity({ steps, live }) {
  if (live) {
    return (
      <div className={styles.working} aria-live="polite">
        <p>Working on your answer</p>
        {steps.length > 0 && <ol>{steps.map((step) => <li key={step}>{step}</li>)}</ol>}
      </div>
    );
  }
  if (!steps?.length) return null;
  return (
    <details className={styles.activity}>
      <summary>What the assistant did <ChevronDown aria-hidden="true" /></summary>
      <ol>{steps.map((step) => <li key={step}>{step}</li>)}</ol>
    </details>
  );
}

/** One question and its reply, while it is being prepared and once it has been checked. */
export default function Exchange({ question, answer, activity, pending, error, onOpenSource }) {
  return (
    <>
      {question && (
        <div className={`brand-block ${styles.citizen}`}>
          <span className="visually-hidden">You asked: </span>
          <p {...langProps(question)}>{question}</p>
        </div>
      )}
      <p className={styles.who}>Sahulat Agent</p>
      {error && <p className={styles.notice}><Info aria-hidden="true" /><span>{error}</span></p>}
      {answer && <Answer answer={answer} onOpenSource={onOpenSource} />}
      <Activity steps={activity} live={pending} />
    </>
  );
}
