import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useBackendHealth } from "../hooks/useBackendHealth";
import {
  addCartItem,
  clearCart,
  clearStoredToken,
  fetchCart,
  fetchCurrentUser,
  getStoredToken,
  loginUser,
  placeOrder,
  registerUser,
  removeCartItem,
  setStoredToken,
  updateCartItem,
  updateUserProfile,
  verifyEmail as verifyEmailApi,
} from "../services/api";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [token, setToken] = useState(() => getStoredToken());
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(() => Boolean(getStoredToken()));
  const [cart, setCart] = useState(null);
  const [cartLoading, setCartLoading] = useState(false);
  const backendHealth = useBackendHealth();

  const refreshCart = useCallback(
    async (activeToken = token) => {
      if (!activeToken) {
        setCart(null);
        return null;
      }
      setCartLoading(true);
      try {
        const data = await fetchCart(activeToken);
        setCart(data);
        return data;
      } catch {
        return null;
      } finally {
        setCartLoading(false);
      }
    },
    [token]
  );

  useEffect(() => {
    let active = true;

    async function validateStoredSession() {
      const stored = getStoredToken();
      if (!stored) {
        if (active) {
          setToken(null);
          setUser(null);
          setCart(null);
          setAuthLoading(false);
        }
        return;
      }

      if (active) setAuthLoading(true);
      try {
        const currentUser = await fetchCurrentUser(stored);
        if (active) {
          setToken(stored);
          setUser(currentUser);
          await refreshCart(stored);
        }
      } catch {
        clearStoredToken();
        if (active) {
          setToken(null);
          setUser(null);
          setCart(null);
        }
      } finally {
        if (active) {
          setAuthLoading(false);
        }
      }
    }

    validateStoredSession();
    return () => {
      active = false;
    };
  }, [refreshCart]);

  const applyAuthSession = async (data) => {
    setStoredToken(data.access_token);
    setToken(data.access_token);
    setUser(data.user);
    setAuthLoading(false);
    await refreshCart(data.access_token);
    return data.user;
  };

  const login = async (credentials) => {
    const data = await loginUser(credentials);
    return applyAuthSession(data);
  };

  const verifyEmail = async (payload) => {
    const data = await verifyEmailApi(payload);
    return applyAuthSession(data);
  };

  const register = async (payload) => {
    return registerUser(payload);
  };

  const logout = () => {
    clearStoredToken();
    setToken(null);
    setUser(null);
    setCart(null);
    setAuthLoading(false);
  };

  const refreshProfile = async () => {
    if (!token) return null;
    const currentUser = await fetchCurrentUser(token);
    setUser(currentUser);
    return currentUser;
  };

  const saveProfile = async (payload) => {
    if (!token) {
      throw new Error("You must be logged in to update your profile.");
    }
    const updatedProfile = await updateUserProfile(payload, token);
    setUser((prev) => (prev ? { ...prev, profile: updatedProfile } : prev));
    return updatedProfile;
  };

  const addToCart = async (dishId, quantity = 1) => {
    const updated = await addCartItem(dishId, quantity, token);
    setCart(updated);
    return updated;
  };

  const updateCartQty = async (itemId, quantity) => {
    if (quantity <= 0) {
      const updated = await removeCartItem(itemId, token);
      setCart(updated);
      return updated;
    }
    const updated = await updateCartItem(itemId, quantity, token);
    setCart(updated);
    return updated;
  };

  const removeFromCart = async (itemId) => {
    const updated = await removeCartItem(itemId, token);
    setCart(updated);
    return updated;
  };

  const emptyCart = async () => {
    const updated = await clearCart(token);
    setCart(updated);
    return updated;
  };

  const submitOrder = async (payload = {}) => {
    const order = await placeOrder(payload, token);
    await refreshCart(token);
    if (payload?.save_address) {
      const refreshedUser = await fetchCurrentUser(token).catch(() => null);
      if (refreshedUser) {
        setUser(refreshedUser);
      }
    }
    return order;
  };

  const toggleMobileNav = () => setMobileNavOpen((prev) => !prev);
  const closeMobileNav = () => setMobileNavOpen(false);

  return (
    <AppContext.Provider
      value={{
        mobileNavOpen,
        toggleMobileNav,
        closeMobileNav,
        backendHealth,
        token,
        user,
        authLoading,
        isAuthenticated: Boolean(token && user),
        login,
        verifyEmail,
        register,
        logout,
        refreshProfile,
        saveProfile,
        cart,
        cartLoading,
        refreshCart,
        addToCart,
        updateCartQty,
        removeFromCart,
        emptyCart,
        submitOrder,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error("useApp must be used inside AppProvider");
  }
  return context;
}
