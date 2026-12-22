import { Link, useLoaderData } from 'react-router';
import styles from './OfficerPage.module.css';

const when = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'medium' });

/** Who did what: decisions on requests and every tool the assistant called, newest first. */
export default function AuditPage() {
  const { entries } = useLoaderData();
  return (
    <div className="container page">
      <title>Audit log | Sahulat Agent</title>
      <Link to="/officer" className={styles.back}>Requests to review</Link>
      <h1>Audit log</h1>
      <p className="lede">The latest 200 actions: requests submitted and decided, and every tool the assistant called, with who asked.</p>
      {/* oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- keyboard users must be able to scroll the wide table */}
      <section className={styles.tableWrap} tabIndex={0} aria-label="Audit log entries">
        <table className={styles.table}>
          <thead><tr><th scope="col">When</th><th scope="col">Who</th><th scope="col">Action</th><th scope="col">On</th><th scope="col">Detail</th></tr></thead>
          <tbody>
            {entries.map((entry, index) => (
              // Entries never move, so their position is a stable key.
              // oxlint-disable-next-line react/no-array-index-key
              <tr key={index}>
                <td><time dateTime={new Date(entry.created_at).toISOString()}>{when.format(entry.created_at)}</time></td>
                <td>{entry.who} <span className={styles.hint}>({entry.role})</span></td>
                <td>{entry.action}</td>
                <td className="reference">{entry.target}</td>
                <td>{entry.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {entries.length === 0 && <p>Nothing has happened yet.</p>}
    </div>
  );
}
