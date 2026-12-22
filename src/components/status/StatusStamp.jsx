import { Check, CircleSlash, CircleX, Clock, FilePen } from 'lucide-react';
import styles from './StatusStamp.module.css';

const STATUSES = {
  draft: { label: 'Draft, not sent', Icon: FilePen },
  withdrawn: { label: 'Withdrawn', Icon: CircleSlash },
  pending: { label: 'Awaiting officer approval', Icon: Clock },
  approved: { label: 'Approved', Icon: Check },
  rejected: { label: 'Rejected', Icon: CircleX },
};

export default function StatusStamp({ status }) {
  const { label, Icon } = STATUSES[status];
  return <span className={`${styles.stamp} ${styles[status]}`}><Icon aria-hidden="true" /> {label}</span>;
}
