import { Check, CircleX, Clock } from 'lucide-react';
import styles from './StatusStamp.module.css';

const STATUSES = {
  pending: { label: 'Awaiting officer approval', Icon: Clock },
  approved: { label: 'Approved', Icon: Check },
  rejected: { label: 'Rejected', Icon: CircleX },
};

export default function StatusStamp({ status }) {
  const { label, Icon } = STATUSES[status];
  return <span className={`${styles.stamp} ${styles[status]}`}><Icon aria-hidden="true" /> {label}</span>;
}
