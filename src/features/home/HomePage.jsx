import { Link, useNavigate } from 'react-router';
import { ArrowRight, Clock } from 'lucide-react';
import QuestionForm from '../assistant/QuestionForm.jsx';
import { sampleAnswers } from '../assistant/sampleAnswers.js';
import styles from './HomePage.module.css';

const questions = Object.fromEntries(sampleAnswers.map(({ id, question }) => [id, question]));

const SHORTCUTS = [
  { label: 'Documents for a domicile', question: questions.domicile },
  { label: 'Fix my name on a record', question: questions.correction },
];

const SERVICES = [
  { name: 'Domicile certificate', about: 'Prove the district you live in', question: questions.domicile },
  { name: 'Birth registration', about: 'Enter a birth and get the receipt', question: questions.birth },
  { name: 'Water supply complaint', about: 'Report low pressure, leaks or no supply', question: questions.water },
  { name: 'Record correction', about: 'Fix a spelling or an address', question: questions.correction },
];

const STEPS = [
  { title: 'You describe the change', text: 'The assistant prepares the request with you.' },
  { title: 'You check it and send it', text: 'Your record stays the same while you wait.' },
  { title: 'An officer decides', text: 'You see the decision, and the reason if it is rejected.' },
];

/** Decorative: the parts of an answer as flat blocks, after the cover of the styling sheet. */
function Blocks() {
  return (
    <div className={styles.blocks} aria-hidden="true">
      <div className={styles.answer}>
        <span>Bring your form, proof of address and a copy of your ID.</span>
        <span className="reference">[1]</span>
      </div>
      <div className={`reference ${styles.where}`}>Section 2</div>
      <div className={styles.lines}><span>Application form</span><span>Proof of address</span><span>Copy of ID</span></div>
      <div className={styles.pending}><Clock /> Awaiting officer approval</div>
    </div>
  );
}

export default function HomePage() {
  const navigate = useNavigate();
  const ask = (question) => navigate('/assistant', { state: { question } });

  return (
    <>
      <title>Sahulat Agent | Cited answers about public services</title>

      <section className="brand-block">
        <div className={`container ${styles.hero}`}>
          <div>
            <h1>Ask about a public service</h1>
            <p className={styles.lede}>Get a short answer with the document it came from.</p>
            <QuestionForm onAsk={ask} placeholder="What do you need help with?" />
            <ul className={styles.shortcuts} aria-label="Common questions">
              {SHORTCUTS.map(({ label, question }) => (
                <li key={label}><button type="button" onClick={() => ask(question)}>{label}</button></li>
              ))}
            </ul>
          </div>
          <Blocks />
        </div>
      </section>

      <section className={`container ${styles.section}`} aria-labelledby="services-heading">
        <h2 id="services-heading">Start with a service</h2>
        <p className={styles.note}>The guidance was written for this demonstration. It is not official.</p>
        <ul className={styles.services}>
          {SERVICES.map(({ name, about, question }) => (
            <li key={name}>
              <button type="button" className="row-button" onClick={() => ask(question)}>
                <span><b>{name}</b><span>{about}</span></span>
                <ArrowRight aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
        <Link to="/services" className={styles.all}>See all services</Link>
      </section>

      <section className={styles.band} aria-labelledby="changes-heading">
        <div className={`container ${styles.section}`}>
          <h2 id="changes-heading">Only an officer can change a record</h2>
          <ol className={styles.steps}>
            {STEPS.map(({ title, text }, index) => (
              <li key={title}>
                <span className={styles.number} aria-hidden="true">{index + 1}</span>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
          <p className={styles.simulated}>
            In this demonstration the officer is simulated. <Link to="/sign-in">Sign in with a demo account</Link> to try both roles.
          </p>
        </div>
      </section>
    </>
  );
}
