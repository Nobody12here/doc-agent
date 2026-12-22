import { useState } from 'react';
import { Link, useLoaderData } from 'react-router';
import { ArrowRight } from 'lucide-react';
import styles from './Services.module.css';

export default function ServicesPage() {
  const { services } = useLoaderData();
  const [search, setSearch] = useState('');
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const found = services.filter(({ name, summary }) => words.every((word) => `${name} ${summary}`.toLowerCase().includes(word)));

  return (
    <div className="container page">
      <title>Services | Sahulat Agent</title>
      <h1>Services</h1>
      <p className="lede">
        {services.some(({ source }) => source)
          ? 'Service pages copied from the ICT Administration website. This is an unofficial demo, not connected to ICT Administration.'
          : 'Sample services, written for this demonstration. This is not official guidance.'}
      </p>
      <div className={styles.search}>
        <label htmlFor="service-search">Search services</label>
        <input id="service-search" type="search" value={search} onChange={(event) => setSearch(event.target.value)} />
        <output htmlFor="service-search">{words.length > 0 && `${found.length} of ${services.length} services`}</output>
      </div>
      {found.length === 0 && <p>No service matches “{search.trim()}”. Try a shorter word, such as “water”.</p>}
      <ul className={styles.list}>
        {found.map(({ id, name, summary }) => (
          <li key={id}>
            <Link to={`/services/${id}`} className="row-button">
              <span><b>{name}</b><span>{summary}</span></span>
              <ArrowRight aria-hidden="true" />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
