import { Link, useLoaderData } from 'react-router';
import { FileText } from 'lucide-react';
import { langProps } from '../../lib/language.js';
import styles from './Services.module.css';

export default function ServicePage() {
  const { service } = useLoaderData();

  return (
    <div className="container page">
      <title>{`${service.name} | Sahulat Agent`}</title>
      <Link to="/services" className={styles.back}>All services</Link>
      <h1>{service.name}</h1>
      <p className="lede">{service.summary}</p>
      <div className={styles.detail}>
        <div>
          <section aria-labelledby="needs-heading">
            <h2 id="needs-heading">What you need</h2>
            <ul className={styles.needs}>{service.requirements.map((item) => <li key={item}>{item}</li>)}</ul>
          </section>
          <section aria-labelledby="steps-heading">
            <h2 id="steps-heading">What to do</h2>
            <ol className={styles.steps}>{service.steps.map((step) => <li key={step}>{step}</li>)}</ol>
          </section>
        </div>
        <aside className={styles.sources} aria-labelledby="sources-heading">
          <h2 id="sources-heading">Where this comes from</h2>
          <p>
            <Link to={`/documents/${service.guide.id}`}>{service.guide.title}</Link>. Sample document. {service.publisher}. Last
            reviewed <time dateTime={service.reviewed}>{service.reviewed}</time>
          </p>
          <h3>Documents</h3>
          <ul>
            {service.documents.map(({ id, title, audience }) => (
              <li key={id}>
                <Link to={`/documents/${id}`}>
                  <FileText aria-hidden="true" />
                  <span><span {...langProps(title)}>{title}</span>{audience === 'internal' && <small>Officers only</small>}</span>
                </Link>
              </li>
            ))}
          </ul>
        </aside>
      </div>
    </div>
  );
}
