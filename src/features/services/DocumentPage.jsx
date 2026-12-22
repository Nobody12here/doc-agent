import { Link, useLoaderData } from 'react-router';
import { Lock } from 'lucide-react';
import SourceNote from './SourceNote.jsx';
import styles from './Services.module.css';

export default function DocumentPage() {
  const { document: shown } = useLoaderData();
  const direction = shown.language === 'ur' ? { lang: 'ur', dir: 'rtl' } : {};

  return (
    <div className="container page">
      <title>{`${shown.title} | Sahulat Agent`}</title>
      {shown.service
        ? <Link to={`/services/${shown.service.id}`} className={styles.back}>{shown.service.name}</Link>
        : <Link to="/services" className={styles.back}>All services</Link>}
      <h1 {...direction}>{shown.title}</h1>
      <p className={styles.meta}>
        <SourceNote {...shown} />
      </p>
      {shown.audience === 'internal' && (
        <p className={styles.internal}><Lock aria-hidden="true" /> Officers only. Citizens cannot open this document.</p>
      )}
      <div className={styles.document} {...direction}>
        {shown.sections.map(({ heading, body }) => (
          <section key={heading}>
            <h2>{heading}</h2>
            {body.split('\n\n').map((block) => (block.startsWith('- ')
              ? <ul key={block}>{block.slice(2).split('\n- ').map((item) => <li key={item}>{item}</li>)}</ul>
              : <p key={block}>{block}</p>))}
          </section>
        ))}
      </div>
    </div>
  );
}
