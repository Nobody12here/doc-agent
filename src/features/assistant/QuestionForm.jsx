import { useId, useRef, useState } from 'react';
import { langProps } from '../../lib/language.js';
import styles from './QuestionForm.module.css';

export default function QuestionForm({ onAsk, placeholder, busy = false }) {
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const input = useRef(null);
  const id = useId();

  function submit(event) {
    event.preventDefault();
    const question = text.trim();
    if (!question || busy) {
      setError(busy ? 'Wait for the current answer to finish.' : 'Write a question first.');
      input.current.focus();
      return;
    }
    setText('');
    onAsk(question);
  }

  function submitOnEnter(event) {
    // isComposing: Enter is choosing a word in an input method, not sending.
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) submit(event);
  }

  return (
    <form className={styles.form} onSubmit={submit} noValidate>
      <label htmlFor={id} className="visually-hidden">Your question</label>
      <div className={styles.frame}>
        <textarea
          ref={input}
          id={id}
          rows={1}
          maxLength={1000}
          placeholder={placeholder}
          value={text}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-hint ${id}-error` : `${id}-hint`}
          onChange={(event) => { setText(event.target.value); setError(''); }}
          onKeyDown={submitOnEnter}
          {...langProps(text)}
        />
        <button type="submit" className={`button ${styles.send}`}>Ask</button>
      </div>
      {error && <p id={`${id}-error`} className={styles.error}>{error}</p>}
      <p id={`${id}-hint`} className={styles.hint}>
        Write in English or <span lang="ur" dir="rtl" className={styles.inlineUrdu}>اردو</span>. Questions are sent to an outside AI
        service that may keep them, so do not enter real personal details.
      </p>
    </form>
  );
}
