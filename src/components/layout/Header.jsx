import { useEffect, useRef, useState } from 'react';
import { Link, NavLink } from 'react-router';
import { Menu, Moon, Sun, X } from 'lucide-react';
import styles from './Header.module.css';

const NAV = [
  { to: '/', label: 'Home' },
  { to: '/assistant', label: 'Assistant' },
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
          <p className={styles.notice}>Demo, sample data only</p>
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
                <li key={to}><NavLink to={to} end className={styles.link} onClick={close}>{label}</NavLink></li>
              ))}
            </ul>
          </nav>
          <ThemeButton />
        </div>
      </div>
    </header>
  );
}
