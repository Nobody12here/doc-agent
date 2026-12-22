import { useRouteLoaderData } from 'react-router';

/** The signed-in demo user, `{ name, role }`, or null. For display only: the server checks every request itself. */
export function useUser() {
  return useRouteLoaderData('session')?.user ?? null;
}
