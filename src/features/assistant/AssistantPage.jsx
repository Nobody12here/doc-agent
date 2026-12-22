import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router';
import { ArrowRight, Plus } from 'lucide-react';
import { api } from '../../lib/api.js';
import { langProps } from '../../lib/language.js';
import { useUser } from '../../lib/session.js';
import { askQuestion } from './ask.js';
import Exchange from './Exchange.jsx';
import QuestionForm from './QuestionForm.jsx';
import SourcePanel from './SourcePanel.jsx';
import styles from './AssistantPage.module.css';

const SUGGESTIONS = [
  'What documents do I need for a domicile certificate?',
  'اسلحہ لائسنس کی تجدید کیسے کروں؟',
  'How do I transfer a vehicle to my name?',
  'How long does a birth certificate take?',
];

const fetchConversations = (save) => api('/conversations').then(({ conversations }) => save(conversations)).catch(() => {});

// Focus moves to the new question so the reply is read next, whichever control sent it.
function focusExchange(node) {
  node?.focus({ preventScroll: true });
  node?.scrollIntoView();
}

function SignInFirst() {
  return (
    <div className="container page">
      <title>Assistant | Sahulat Agent</title>
      <h1>Sign in to ask questions</h1>
      <p className="lede">The assistant is for the demo accounts, so each person’s conversations stay their own.</p>
      <div className="actions"><Link to="/sign-in" state={{ from: '/assistant' }} className="button">Sign in</Link></div>
    </div>
  );
}

function Assistant() {
  const passedQuestion = useLocation().state?.question;
  const [conversationId, setConversationId] = useState(null);
  const [exchanges, setExchanges] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [source, setSource] = useState(null);
  const [busy, setBusy] = useState(false);
  const passedAsked = useRef(false);

  const started = exchanges.length > 0;
  const asked = new Set(exchanges.map(({ question }) => question));
  const suggestions = SUGGESTIONS.filter((question) => !asked.has(question)).slice(0, started ? 2 : undefined);

  useEffect(() => { fetchConversations(setConversations); }, []);

  function update(index, change) {
    setExchanges((current) => current.map((exchange, i) => (i === index ? { ...exchange, ...change(exchange) } : exchange)));
  }

  async function ask(question) {
    if (busy) return;
    setSource(null);
    setBusy(true);
    const index = exchanges.length;
    setExchanges((current) => [...current, { question, activity: [], pending: true }]);
    try {
      await askQuestion({
        question,
        conversationId,
        onEvent(event) {
          if (event.type === 'conversation') setConversationId(event.id);
          if (event.type === 'activity') update(index, (exchange) => ({ activity: [...exchange.activity, event.text] }));
          if (event.type === 'answer') update(index, () => ({ answer: event.answer, activity: event.activity, pending: false }));
        },
      });
    } catch (error) {
      update(index, () => ({ error: error.message, pending: false }));
    } finally {
      setBusy(false);
      fetchConversations(setConversations);
    }
  }

  // A question typed on the home page is asked once, on arrival.
  useEffect(() => {
    if (passedQuestion && !passedAsked.current) {
      passedAsked.current = true;
      ask(passedQuestion);
    }
  });

  function startAgain() {
    setSource(null);
    setConversationId(null);
    setExchanges([]);
  }

  async function open(id) {
    setSource(null);
    try {
      const { conversation } = await api(`/conversations/${encodeURIComponent(id)}`);
      setConversationId(id);
      setExchanges(conversation.exchanges);
    } catch (error) {
      setExchanges([{ question: '', error: error.message }]);
    }
  }

  return (
    <div className={styles.page} data-source-open={Boolean(source)}>
      <title>Assistant | Sahulat Agent</title>

      <aside className={styles.side} aria-label="Your conversations">
        <button type="button" className="button" onClick={startAgain} disabled={busy}><Plus aria-hidden="true" /> New conversation</button>
        {started && (
          <>
            <h2>This conversation</h2>
            <ol>
              {exchanges.map(({ question }, index) => (
                <li key={index}>
                  <button type="button" onClick={() => focusExchange(document.getElementById(`exchange-${index}`))} {...langProps(question)}>
                    {question}
                  </button>
                </li>
              ))}
            </ol>
          </>
        )}
        {conversations.length > 0 && (
          <>
            <h2>Earlier conversations</h2>
            <ol>
              {conversations.filter(({ id }) => id !== conversationId).map(({ id, title }) => (
                <li key={id}>
                  <button type="button" onClick={() => open(id)} disabled={busy} {...langProps(title)}>{title}</button>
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
            {exchanges.map((exchange, index) => (
              <li key={index} id={`exchange-${index}`} ref={index === exchanges.length - 1 ? focusExchange : undefined} tabIndex={-1}>
                <Exchange {...exchange} onOpenSource={(passage, number) => setSource({ passage, number })} />
              </li>
            ))}
          </ol>
        )}
        {suggestions.length > 0 && (
          <section className={styles.samples} aria-labelledby="samples-heading">
            <h2 id="samples-heading">{started ? 'Try another question' : 'Questions to try'}</h2>
            <ul>
              {suggestions.map((question) => (
                <li key={question}>
                  <button type="button" className="row-button" onClick={() => ask(question)} disabled={busy}>
                    <span {...langProps(question)}>{question}</span>
                    <ArrowRight aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
        <div className={styles.composer}>
          <QuestionForm onAsk={ask} busy={busy} placeholder={started ? 'Ask another question' : 'Write your question'} />
        </div>
      </div>

      <SourcePanel source={source} onClose={() => setSource(null)} />
    </div>
  );
}

export default function AssistantPage() {
  return useUser() ? <Assistant /> : <SignInFirst />;
}
