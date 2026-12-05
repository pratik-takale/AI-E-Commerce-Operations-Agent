import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

const CartContext = createContext(null);
const KEY = "cart_v1";
export const MAX_LINE_QTY = 10;   // same limit the AI assistant uses

function load() {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || "[]");
    if (!Array.isArray(raw)) return [];
    return raw
      .filter((i) => Number.isInteger(i.id) && Number.isInteger(i.qty) && i.qty > 0)
      .map((i) => ({ id: i.id, qty: Math.min(i.qty, MAX_LINE_QTY) }));
  } catch {
    return [];
  }
}

export function CartProvider({ children }) {
  const [items, setItems] = useState(load);

  // Only product ids and quantities are stored. Prices are always read fresh from the server.
  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(items));
    } catch {
      // storage can be full or blocked: the cart still works for this visit
    }
  }, [items]);

  const add = useCallback((id, qty = 1) => {
    setItems((list) => {
      const found = list.find((i) => i.id === id);
      if (found) return list.map((i) => (i.id === id ? { ...i, qty: Math.min(i.qty + qty, MAX_LINE_QTY) } : i));
      return [...list, { id, qty: Math.min(qty, MAX_LINE_QTY) }];
    });
  }, []);

  const setQty = useCallback((id, qty) => {
    setItems((list) =>
      qty <= 0 ? list.filter((i) => i.id !== id) : list.map((i) => (i.id === id ? { ...i, qty: Math.min(qty, MAX_LINE_QTY) } : i))
    );
  }, []);

  const remove = useCallback((id) => setItems((list) => list.filter((i) => i.id !== id)), []);
  const clear = useCallback(() => setItems([]), []);
  const count = items.reduce((total, i) => total + i.qty, 0);

  const value = useMemo(() => ({ items, count, add, setQty, remove, clear }), [items, count, add, setQty, remove, clear]);
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart() {
  const context = useContext(CartContext);
  if (!context) throw new Error("useCart must be used inside CartProvider");
  return context;
}