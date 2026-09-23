import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Phone, CreditCard, Landmark, ShieldAlert, Link2, ArrowUpRight } from 'lucide-react';

const ENTITY_ICONS = {
  phone: Phone,
  upi: CreditCard,
  bank_account: Landmark,
};

export function EntityHotspots({ hotspots = [] }) {
  const navigate = useNavigate();

  return (
    <div className="entity-hotspots-panel">
      <div className="hotspots-header">
        <div className="hotspots-header-left">
          <Link2 size={16} />
          <h3>Entity Hotspots</h3>
        </div>
        <button
          className="btn btn-xs btn-ghost"
          onClick={() => navigate('/watchlist')}
        >
          View All <ArrowUpRight size={12} />
        </button>
      </div>

      {hotspots.length === 0 ? (
        <div className="hotspots-empty">
          <Link2 size={24} />
          <p>No shared entities detected yet.</p>
        </div>
      ) : (
        <div className="hotspots-list">
          {hotspots.map((ent, i) => {
            const Icon = ENTITY_ICONS[ent.type] || Link2;
            return (
              <div key={ent.entity_id || i} className="hotspot-row">
                <div className="hotspot-icon-wrap">
                  <Icon size={14} />
                </div>
                <div className="hotspot-info">
                  <span className="hotspot-type-label">{ent.type?.replace('_', ' ').toUpperCase()}</span>
                  <span className="hotspot-value">{ent.value}</span>
                </div>
                <div className="hotspot-meta">
                  <span className="hotspot-case-count">
                    {ent.case_count} case{ent.case_count !== 1 ? 's' : ''}
                  </span>
                  {ent.on_watchlist && (
                    <span className="hotspot-watchlist-badge">
                      <ShieldAlert size={11} />
                      WATCHLIST
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default EntityHotspots;
