import React, { createContext, useContext, useState, useEffect } from 'react';
import { login as apiLogin, getMe } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem('sentinel_user');
    return saved ? JSON.parse(saved) : null;
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const verifyToken = async () => {
      const token = localStorage.getItem('sentinel_token');
      if (token) {
        try {
          const resp = await getMe();
          setUser(resp.data);
          localStorage.setItem('sentinel_user', JSON.stringify(resp.data));
        } catch {
          localStorage.removeItem('sentinel_token');
          localStorage.removeItem('sentinel_user');
          setUser(null);
        }
      }
      setLoading(false);
    };
    verifyToken();
  }, []);

  const login = async (email, password) => {
    const resp = await apiLogin(email, password);
    const data = resp.data;
    localStorage.setItem('sentinel_token', data.access_token);
    localStorage.setItem('sentinel_user', JSON.stringify(data.analyst));
    setUser(data.analyst);
    return data.analyst;
  };

  const logout = () => {
    localStorage.removeItem('sentinel_token');
    localStorage.removeItem('sentinel_user');
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, login, logout, loading, isAuthenticated: !!user }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuthContext() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuthContext must be used within an AuthProvider');
  }
  return context;
}
