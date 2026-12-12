import { useSyncExternalStore } from "react";

const subscribe = () => () => {};

/** False on the server and during hydration, true afterwards. Screens that render from the
 *  persisted query cache wait for it, so the first client render matches the server HTML. */
export const useHydrated = () => useSyncExternalStore(subscribe, () => true, () => false);
