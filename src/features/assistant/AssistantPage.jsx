import { useState } from 'react';
import { useLocation } from 'react-router';
import { ArrowRight, Plus } from 'lucide-react';
import { langProps } from '../../lib/language.js';
import Exchange from './Exchange.jsx';
import QuestionForm from './QuestionForm.jsx';
import SourcePanel from './SourcePanel.jsx';
import { sampleAnswers } from './sampleAnswers.js';
import styles from './AssistantPage.module.css';

function toExchange(question, id) {
  return { id, question, answer: sampleAnswers.find((sample) => sample.question === question) };
}

// Focus moves to the new question so the reply is read next, whichever control sent it.
function focusExchange(node) {
  node?.focus({ preventScroll: true });
  node?.scrollIntoView();
}

export default function AssistantPage() {
  const passedQuestion = useLocation().state?.question;
  const [exchanges, setExchanges] = useState(() => (passedQuestion ? [toExchange(passedQuestion, 0)] : []));
  const [source, setSource] = useState(null);

  const started = exchanges.length > 0;
  const asked = new Set(exchanges.map(({ question }) => question));
  // Once a conversation is under way, two suggestions are enough.
  const suggestions = sampleAnswers.filter(({ question }) => !asked.has(question)).slice(0, started ? 2 : undefined);

  function ask(question) {
    setSource(null);
    setExchanges((current) => [...current, toExchange(question, current.length)]);
  }

  function startAgain() {
    setSource(null);
    setExchanges([]);
  }

  return (
    <div className={styles.page} data-source-open={Boolean(source)}>
      <title>Assistant | Sahulat Agent</title>

      <aside className={styles.side} aria-label="This conversation">
        <button type="button" className="button" onClick={startAgain}><Plus aria-hidden="true" /> New conversation</button>
        {started && (
          <>
            <h2>Your questions</h2>
            <ol>
              {exchanges.map(({ id, question }) => (
                <li key={id}>
                  <button type="button" onClick={() => focusExchange(document.getElementById(`exchange-${id}`))} {...langProps(question)}>
                    {question}
                  </button>
                </li>
              ))}
            </ol>
          </>
        )}
      </aside>

      <div className={styles.conversation}>
        <h1 className={started ? 'visually-hidden' : undefined}>What do you need help with?</h1>
        {started && (
          <ol className={styles.exchanges} aria-label="Conversation">
            {exchanges.map(({ id, question, answer }) => (
              <li key={id} id={`exchange-${id}`} ref={focusExchange} tabIndex={-1}>
                <Exchange question={question} answer={answer} onOpenSource={(documentId, number) => setSource({ id: documentId, number })} />
              </li>
            ))}
          </ol>
        )}
        {suggestions.length > 0 && (
          <section className={styles.samples} aria-labelledby="samples-heading">
            <h2 id="samples-heading">{started ? 'Try another sample question' : 'Sample questions'}</h2>
            <ul>
              {suggestions.map(({ id, question }) => (
                <li key={id}>
                  <button type="button" className="row-button" onClick={() => ask(question)}>
                    <span {...langProps(question)}>{question}</span>
                    <ArrowRight aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
        <div className={styles.composer}>
          <QuestionForm onAsk={ask} placeholder={started ? 'Ask another question' : 'Write your question'} />
        </div>
      </div>

      <SourcePanel source={source} onClose={() => setSource(null)} />
    </div>
  );
}
