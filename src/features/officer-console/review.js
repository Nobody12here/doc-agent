// Interface preview only. The server will own these rules once it exists.

export const sampleRequests = [
  { reference: 'SA-DEMO-000123', type: 'Name correction', from: 'Demo Citzen', to: 'Demo Citizen', status: 'pending' },
  { reference: 'SA-DEMO-000121', type: 'Address correction', from: '12 Sample Road', to: '21 Sample Road', status: 'pending' },
  { reference: 'SA-DEMO-000118', type: 'Name correction', from: 'Test Persn', to: 'Test Person', status: 'approved' },
];

/** Returns the decided request. Throws if it was already decided or a rejection has no reason. */
export function decide(request, status, reason = '') {
  if (request.status !== 'pending') throw new Error('This request has already been decided.');
  if (status !== 'approved' && status !== 'rejected') throw new Error('Unknown decision.');
  if (status === 'rejected' && !reason.trim()) throw new Error('Write a reason first.');
  return { ...request, status, reason: reason.trim() };
}
