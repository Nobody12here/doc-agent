import { useRef, useState } from 'react';
import Comparison from '../../components/status/Comparison.jsx';
import StatusStamp from '../../components/status/StatusStamp.jsx';
import { decide, sampleRequests } from './review.js';
import styles from './OfficerPage.module.css';

function Decision({ request, onDecide }) {
  const [step, setStep] = useState('choose');
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const field = useRef(null);

  function reject(event) {
    event.preventDefault();
    if (reason.trim()) onDecide('rejected', reason);
    else {
      setError('Write a reason first.');
      field.current.focus();
    }
  }

  if (request.status !== 'pending') {
    return (
      <div className={styles.outcome}>
        <p>{request.status === 'approved' ? 'The change was approved.' : 'The record was not changed.'}</p>
        {request.reason && <p><strong>Reason:</strong> {request.reason}</p>}
      </div>
    );
  }

  if (step === 'approve') {
    return (
      <div>
        <p id="confirm-approval"><strong>Approve this change?</strong> You cannot undo the decision.</p>
        <div className={styles.actions}>
          {/* oxlint-disable-next-line jsx-a11y/no-autofocus -- it replaces the button that was just pressed */}
          <button type="button" className="button" autoFocus aria-describedby="confirm-approval" onClick={() => onDecide('approved')}>Yes, approve</button>
          <button type="button" className="button secondary" onClick={() => setStep('choose')}>Go back</button>
        </div>
      </div>
    );
  }

  if (step === 'reject') {
    return (
      <form onSubmit={reject} noValidate>
        <label htmlFor="reason">Reason for rejecting</label>
        <p id="reason-hint" className={styles.hint}>The citizen will see this.</p>
        {/* oxlint-disable jsx-a11y/no-autofocus -- it replaces the button that was just pressed */}
        <textarea
          ref={field}
          id="reason"
          rows={3}
          maxLength={500}
          autoFocus
          value={reason}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? 'reason-hint reason-error' : 'reason-hint'}
          onChange={(event) => { setReason(event.target.value); setError(''); }}
        />
        {/* oxlint-enable jsx-a11y/no-autofocus */}
        {error && <p id="reason-error" className={styles.error}>{error}</p>}
        <div className={styles.actions}>
          <button type="submit" className="button danger">Reject request</button>
          <button type="button" className="button secondary" onClick={() => setStep('choose')}>Go back</button>
        </div>
      </form>
    );
  }

  return (
    <div className={styles.actions}>
      <button type="button" className="button" onClick={() => setStep('approve')}>Approve</button>
      <button type="button" className="button secondary" onClick={() => setStep('reject')}>Reject</button>
    </div>
  );
}

export default function OfficerPage() {
  const [requests, setRequests] = useState(sampleRequests);
  const [openReference, setOpenReference] = useState(sampleRequests[0].reference);
  const heading = useRef(null);
  const open = requests.find(({ reference }) => reference === openReference);
  const waiting = requests.filter(({ status }) => status === 'pending').length;

  function show(reference) {
    setOpenReference(reference);
    heading.current.focus();
  }

  function record(status, reason) {
    setRequests(requests.map((request) => (request === open ? decide(request, status, reason) : request)));
    heading.current.focus();
  }

  return (
    <div className={`container ${styles.page}`}>
      <title>Officer review | Sahulat Agent</title>
      <section aria-labelledby="queue-heading">
        <h1 id="queue-heading">Requests to review</h1>
        <p className={styles.count}>{waiting} waiting. Sample requests, reset when you reload.</p>
        <ul className={styles.queue}>
          {requests.map(({ reference, type, status }) => (
            <li key={reference}>
              <button type="button" aria-current={reference === openReference ? 'true' : undefined} onClick={() => show(reference)}>
                <span className="reference">{reference}</span>
                <b>{type}</b>
                <StatusStamp status={status} />
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className={styles.request} aria-labelledby="request-heading">
        <p className="reference">{open.reference}</p>
        <h2 id="request-heading" ref={heading} tabIndex={-1}>{open.type}</h2>
        <StatusStamp status={open.status} />
        <div className={styles.values}><Comparison from={open.from} to={open.to} /></div>
        <Decision key={`${open.reference}-${open.status}`} request={open} onDecide={record} />
      </section>
    </div>
  );
}
