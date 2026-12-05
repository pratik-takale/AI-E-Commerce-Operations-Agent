import { createContext, useCallback, useContext, useMemo, useState } from "react";

const StoreUiContext = createContext(null);

export function StoreUiProvider({ children }) {
  const [chatOpen, setChatOpen] = useState(false);
  const [pending, setPending] = useState(null);   // a message the widget should send once

  const openChat = useCallback((message) => {
    setChatOpen(true);
    if (message) setPending({ id: Date.now(), text: message });
  }, []);
  const closeChat = useCallback(() => setChatOpen(false), []);

  const value = useMemo(() => ({ chatOpen, pending, openChat, closeChat }), [chatOpen, pending, openChat, closeChat]);
  return <StoreUiContext.Provider value={value}>{children}</StoreUiContext.Provider>;
}

export function useStoreUi() {
  const context = useContext(StoreUiContext);
  if (!context) throw new Error("useStoreUi must be used inside StoreUiProvider");
  return context;
}