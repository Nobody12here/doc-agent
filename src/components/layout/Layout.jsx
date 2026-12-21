import { useEffect, useRef } from 'react';
import { Outlet, ScrollRestoration, useLocation } from 'react-router';
import Header from './Header.jsx';
import styles from './Layout.module.css';

export default function Layout() {
  const { pathname } = useLocation();
  const main = useRef(null);
  const lastPath = useRef(pathname);

  // Move focus to the new page so keyboard and screen reader users do not stay on the old link.
  useEffect(() => {
    if (lastPath.current === pathname) return;
    lastPath.current = pathname;
    if (!main.current.contains(document.activeElement)) main.current.focus({ preventScroll: true });
  }, [pathname]);

  return (
    <div className={styles.page}>
      <a className={styles.skip} href="#main">Skip to main content</a>
      <Header />
      <main id="main" ref={main} tabIndex={-1} className={styles.main}><Outlet /></main>
      <footer className={styles.footer}>
        <div className="container">
          <p>
            Demonstration project. Information, records, and approval workflows shown here use sample data and are
            not connected to government systems.
          </p>
        </div>
      </footer>
      <ScrollRestoration />
    </div>
  );
}
