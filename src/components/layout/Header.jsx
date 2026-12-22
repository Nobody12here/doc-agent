import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate, useRevalidator } from 'react-router';
import { Menu, Moon, Sun, X } from 'lucide-react';
import { api } from '../../lib/api.js';
import { useUser } from '../../lib/session.js';
import styles from './Header.module.css';

const NAV = [
  { to: '/', label: 'Home' },
  { to: '/services', label: 'Services' },
  { to: '/assistant', label: 'Assistant' },
  { to: '/requests', label: 'My requests' },
  { to: '/officer', label: 'Officer' },
];

function ThemeButton() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme);
  const next = theme === 'dark' ? 'light' : 'dark';
  const Icon = next === 'dark' ? Moon : Sun;

  function change() {
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('theme', next); } catch { /* storage blocked: the choice lasts for this visit */ }
    setTheme(next);
  }

  return (
    <button type="button" className={styles.control} onClick={change}>
      <Icon aria-hidden="true" /> {next === 'dark' ? 'Dark theme' : 'Light theme'}
    </button>
  );
}

function Account({ onNavigate }) {
  const user = useUser();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { revalidate } = useRevalidator();
  const [error, setError] = useState('');

  async function signOut() {
    try {
      await api('/session', { method: 'DELETE' });
    } catch (problem) {
      setError(problem.message);
      return;
    }
    setError('');
    onNavigate();
    // Leave first, so a page only officers can open does not flash an error.
    await navigate('/');
    await revalidate();
  }

  if (!user) {
    // From the sign-in page itself there is nowhere to come back to.
    const state = pathname === '/' || pathname === '/sign-in' ? undefined : { from: pathname };
    return <NavLink to="/sign-in" state={state} className={styles.link} onClick={onNavigate}>Sign in</NavLink>;
  }
  return (
    <div className={styles.account}>
      <span>{user.name}</span>
      <button type="button" className={styles.control} onClick={signOut}>Sign out</button>
      {error && <span role="alert">{error}</span>}
    </div>
  );
}

export default function Header() {
  const [open, setOpen] = useState(false);
  const menuButton = useRef(null);
  const close = () => setOpen(false);

  useEffect(() => {
    if (!open) return undefined;
    function closeOnEscape(event) {
      if (event.key !== 'Escape') return;
      setOpen(false);
      menuButton.current.focus();
    }
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [open]);

  return (
    <header className={`brand-block ${styles.header}`}>
      <div className={`container ${styles.bar}`}>
        <div className={styles.identity}>
          <Link to="/" className={styles.brand} onClick={close}>Sahulat Agent</Link>
          <p className={styles.notice}>Unofficial demo, not a government site</p>
        </div>
        <button
          ref={menuButton}
          type="button"
          className={`${styles.control} ${styles.menuButton}`}
          aria-expanded={open}
          aria-controls="site-menu"
          onClick={() => setOpen(!open)}
        >
          {open ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />} Menu
        </button>
        <div id="site-menu" className={styles.menu} data-open={open}>
          <nav aria-label="Main">
            <ul className={styles.links}>
              {NAV.map(({ to, label }) => (
                <li key={to}><NavLink to={to} end={to === '/'} className={styles.link} onClick={close}>{label}</NavLink></li>
              ))}
            </ul>
          </nav>
          <ThemeButton />
          <Account onNavigate={close} />
        </div>
      </div>
    </header>
  );
}
