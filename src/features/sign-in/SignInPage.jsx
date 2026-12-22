import { useRef, useState } from 'react';
import { useLocation, useNavigate, useRevalidator } from 'react-router';
// Public on purpose: shown so a visitor can try both roles. The server reads the same file.
import demoAccounts from '../../../shared/demo-accounts.json';
import { api } from '../../lib/api.js';
import styles from './SignInPage.module.css';

const ABOUT = {
  citizen: 'Ask questions and send sample requests',
  officer: 'Review requests and read officer guides',
};

export default function SignInPage() {
  const [values, setValues] = useState({ username: '', password: '' });
  const [error, setError] = useState('');
  const [sending, setSending] = useState(false);
  const form = useRef(null);
  const from = useLocation().state?.from;
  const navigate = useNavigate();
  const { revalidate } = useRevalidator();

  const change = ({ target }) => { setValues({ ...values, [target.name]: target.value }); setError(''); };

  function choose({ username, password }) {
    setValues({ username, password });
    setError('');
    form.current.querySelector('[type=submit]').focus();
  }

  async function submit(event) {
    event.preventDefault();
    if (sending) return;
    const username = values.username.trim();
    if (!username || !values.password) {
      setError('Enter a username and a password.');
      form.current.elements[username ? 'password' : 'username'].focus();
      return;
    }
    setSending(true);
    try {
      const { user } = await api('/session', { method: 'POST', body: { username, password: values.password } });
      await revalidate();
      navigate(from ?? (user.role === 'officer' ? '/officer' : '/assistant'), { replace: true });
    } catch (problem) {
      setError(problem.message);
      setSending(false);
    }
  }

  return (
    <div className={`container page ${styles.page}`}>
      <title>Sign in | Sahulat Agent</title>
      <div>
        <h1>Sign in</h1>
        <p className="lede">Demo accounts only. Do not use a password you use anywhere else.</p>
        <form ref={form} className={styles.form} onSubmit={submit} noValidate>
          <label htmlFor="username">Username</label>
          <input id="username" name="username" autoComplete="username" autoCapitalize="none" spellCheck="false" maxLength={50} value={values.username} onChange={change} aria-describedby="sign-in-error" />
          <label htmlFor="password">Password</label>
          <input id="password" name="password" type="password" autoComplete="current-password" maxLength={200} value={values.password} onChange={change} aria-describedby="sign-in-error" />
          <p id="sign-in-error" role="alert" className={styles.error}>{error}</p>
          <button type="submit" className="button" aria-disabled={sending}>{sending ? 'Signing in' : 'Sign in'}</button>
        </form>
      </div>

      <section className={styles.accounts} aria-labelledby="accounts-heading">
        <h2 id="accounts-heading">Demo accounts</h2>
        <p>Choose one to fill in the form.</p>
        <ul>
          {demoAccounts.map((account) => (
            <li key={account.username}>
              <button type="button" onClick={() => choose(account)}>
                <b>{account.name}</b>
                <span>{ABOUT[account.role]}</span>
                <span className="reference">{account.username} / {account.password}</span>
              </button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
