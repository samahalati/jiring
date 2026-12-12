type Listener = (message: string) => void;
const listeners = new Set<Listener>();
export const toast = (message: string) => listeners.forEach((l) => l(message));
export const onToast = (l: Listener) => (listeners.add(l), () => void listeners.delete(l));
