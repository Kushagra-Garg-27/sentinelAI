import { useState, useCallback } from 'react';
import {
  getWatchlist,
  addToWatchlist as apiAddToWatchlist,
  removeFromWatchlist as apiRemoveFromWatchlist,
} from '../api/client';

export function useWatchlist() {
  const [entries, setEntries] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetchWatchlist = useCallback(async (typeFilter) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await getWatchlist(typeFilter || undefined);
      setEntries(resp.data?.entries || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to fetch watchlist');
    } finally {
      setLoading(false);
    }
  }, []);

  const addEntry = useCallback(async (data) => {
    setLoading(true);
    try {
      await apiAddToWatchlist(data);
      await fetchWatchlist();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to add to watchlist');
      throw err;
    } finally {
      setLoading(false);
    }
  }, [fetchWatchlist]);

  const removeEntry = useCallback(async (entityId) => {
    setLoading(true);
    try {
      await apiRemoveFromWatchlist(entityId);
      await fetchWatchlist();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to remove from watchlist');
      throw err;
    } finally {
      setLoading(false);
    }
  }, [fetchWatchlist]);

  return {
    entries,
    loading,
    error,
    fetchWatchlist,
    addEntry,
    removeEntry,
  };
}
