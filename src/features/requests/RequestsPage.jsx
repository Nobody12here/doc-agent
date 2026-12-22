import { Link, useLoaderData } from 'react-router';
import { ArrowRight } from 'lucide-react';
import StatusStamp from '../../components/status/StatusStamp.jsx';
import styles from './Requests.module.css';

/** The signed-in citizen's demo record and requests. The loader returns null for anyone else. */
export default function RequestsPage() {
  const data = useLoaderData();

  if (!data) {
    return (
      <div className="container page">
        <title>My requests | Sahulat Agent</title>
        <h1>My requests</h1>
        <p className="lede">Sign in with a demo citizen account to see its record and requests.</p>
        <div className="actions"><Link to="/sign-in" state={{ from: '/requests' }} className="button">Sign in</Link></div>
      </div>
    );
  }

  const { record, requests } = data;
  return (
    <div className="container page">
      <title>My requests | Sahulat Agent</title>
      <h1>My requests</h1>
      {record && (
        <section className={styles.record} aria-labelledby="record-heading">
          <h2 id="record-heading">Your demo record <span className="reference">{record.id}</span></h2>
          <p className={styles.demo}>Made-up details for this demonstration.</p>
          <dl className={styles.details}>
            <div><dt>Full name</dt><dd>{record.full_name}</dd></div>
            <div><dt>Address</dt><dd>{record.address}</dd></div>
          </dl>
        </section>
      )}
      <h2 className={styles.listHeading}>Requests</h2>
      {requests.length === 0 ? (
        <p>
          No requests yet. Ask the <Link to="/assistant">assistant</Link> to correct your name or address, or to make a complaint.
        </p>
      ) : (
        <ul className={styles.list}>
          {requests.map((request) => (
            <li key={request.reference}>
              <Link to={`/requests/${request.reference}`} className="row-button">
                <span>
                  <b>{request.title}</b>
                  <span className="reference">{request.reference}</span>
                </span>
                <StatusStamp status={request.status} />
                <ArrowRight aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
