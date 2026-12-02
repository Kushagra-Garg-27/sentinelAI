import React, { useEffect, useState } from 'react';
import {
  Mic,
  Search,
  Share2,
  Zap,
  ShieldCheck,
  ArrowRight,
  Database,
  Layers,
} from 'lucide-react';
import { healthCheckReady } from '../../api/client';

const buildAgents = (llmModel) => [
  {
    name: 'Evidence Ingestion & Normalization',
    icon: Database,
    type: 'Deterministic Pipeline',
    typeClass: 'badge-deterministic',
    role: 'Multi-modal ingress convergence',
    description:
      'Validates audio, visual screenshots (Tesseract OCR), complaint text, and financial transactions. Normalizes data into typed schemas.',
    technologies: ['FastAPI', 'Pydantic v2', 'Tesseract OCR', 'SQLAlchemy Async'],
  },
  {
    name: 'Voice Intelligence Agent',
    icon: Mic,
    type: 'Hybrid AI Agent',
    typeClass: 'badge-ai',
    role: 'Linguistic coercion & acoustic cue extraction',
    description:
      'Transcribes speech via faster-whisper (CTranslate2) and analyzes transcripts for authority impersonation and urgency/fear pressure tactics with deterministic heuristic fallbacks.',
    technologies: ['faster-whisper ASR', `${llmModel} Prompting`, 'Regex Linguistic Rules'],
  },
  {
    name: 'Fraud Intelligence Agent',
    icon: Search,
    type: 'Hybrid AI Agent',
    typeClass: 'badge-ai',
    role: 'Typology classification & watchlist correlation',
    description:
      'Maps narrative evidence into standard cybercrime typologies (Digital Arrest, Customs Courier, Investment Scam, Sextortion) and performs deterministic watchlist lookups.',
    technologies: [`${llmModel} Classification`, 'PostgreSQL B-Tree Indexing', 'Normalized exact match'],
  },
  {
    name: 'Graph & Geo Intelligence Agent',
    icon: Share2,
    type: 'Graph Algorithms & Geospatial',
    typeClass: 'badge-graph',
    role: 'Cross-case linkage & Louvain syndicate clustering',
    description:
      'Extracts phones, UPI handles, and bank accounts. Builds dynamic co-occurrence graph across historical cases and clusters multi-suspect rings using Louvain modularity.',
    technologies: ['NetworkX', 'python-louvain', 'Entity Normalization', 'GeoIP/IFSC'],
  },
  {
    name: 'Threat Fusion Scorer & Explainer',
    icon: Zap,
    type: 'Explainable AI & Scorer',
    typeClass: 'badge-fusion',
    role: 'Auditable mathematical scoring & grounded narrative',
    description:
      'Fuses signals into an auditable 0-100 risk score and priority tier (HIGH/MEDIUM/LOW). Generates human-explainable threat briefings strictly grounded in extracted evidence.',
    technologies: ['Deterministic Scorer', `${llmModel} Grounded Reasoning`, 'Safety Guardrails'],
  },
  {
    name: 'Human-in-the-Loop Governance',
    icon: ShieldCheck,
    type: 'Human-in-the-Loop',
    typeClass: 'badge-human',
    role: 'Operational oversight & active watchlist feedback',
    description:
      'Law enforcement analysts review explainable assessments and record binding decisions. Confirmed fraud immediately promotes entities to the live watchlist.',
    technologies: ['Role-Based Access Control', 'Immutable Audit Trails', 'Active Learning Loop'],
  },
];

export function ArchitecturePage() {
  const [llmModel, setLlmModel] = useState('model unavailable');

  useEffect(() => {
    let mounted = true;
    const loadModel = async () => {
      try {
        const resp = await healthCheckReady();
        const model = resp?.data?.components?.llm?.model;
        if (mounted && model) {
          setLlmModel(model);
        }
      } catch {
        if (mounted) {
          setLlmModel('model unavailable');
        }
      }
    };
    loadModel();
    return () => {
      mounted = false;
    };
  }, []);

  const AGENTS = buildAgents(llmModel);

  return (
    <div className="page-container architecture-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Platform Intelligence Architecture</h1>
          <p className="page-subtitle">
            Human-supervised multi-agent LangGraph state machine with deterministic guardrails and analyst governance
          </p>
        </div>
      </div>

      {/* Visual Pipeline Flow */}
      <div className="architecture-flow-card">
        <div className="flow-card-header">
          <Layers size={18} />
          <h3>LangGraph StateGraph Execution Pipeline</h3>
        </div>
        <p className="flow-desc">
          State flows through typed acyclic agent nodes. Each specialist contributes intermediate signals,
          telemetry, and topological graph updates before entering Threat Fusion.
        </p>

        <div className="flow-steps-grid">
          <div className="flow-step-box">
            <span className="step-num">01</span>
            <div className="step-title">Ingestion & OCR</div>
            <div className="step-sub">Normalization</div>
          </div>
          <div className="flow-arrow"><ArrowRight size={16} /></div>

          <div className="flow-step-box">
            <span className="step-num">02</span>
            <div className="step-title">Voice Agent</div>
            <div className="step-sub">Whisper ASR</div>
          </div>
          <div className="flow-arrow"><ArrowRight size={16} /></div>

          <div className="flow-step-box">
            <span className="step-num">03</span>
            <div className="step-title">Fraud Agent</div>
            <div className="step-sub">Typology Taxonomy</div>
          </div>
          <div className="flow-arrow"><ArrowRight size={16} /></div>

          <div className="flow-step-box">
            <span className="step-num">04</span>
            <div className="step-title">Graph Agent</div>
            <div className="step-sub">Louvain Rings</div>
          </div>
          <div className="flow-arrow"><ArrowRight size={16} /></div>

          <div className="flow-step-box active-fusion">
            <span className="step-num">05</span>
            <div className="step-title">Threat Fusion</div>
            <div className="step-sub">Scoring &amp; {llmModel}</div>
          </div>
          <div className="flow-arrow"><ArrowRight size={16} /></div>

          <div className="flow-step-box human-box">
            <span className="step-num">06</span>
            <div className="step-title">Human Analyst</div>
            <div className="step-sub">Watchlist Feedback</div>
          </div>
        </div>
      </div>

      {/* Agents Detailed Grid */}
      <div className="section-title-row">
        <h3>Specialist Agent Specifications</h3>
        <span className="text-muted">Modular architecture enforcing strict separation of concerns</span>
      </div>

      <div className="agents-grid">
        {AGENTS.map((agent, i) => {
          const Icon = agent.icon;
          return (
            <div key={i} className="agent-card">
              <div className="agent-card-header">
                <div className="agent-icon-wrap">
                  <Icon size={20} />
                </div>
                <span className={`agent-tag ${agent.typeClass}`}>{agent.type}</span>
              </div>

              <h3 className="agent-name">{agent.name}</h3>
              <div className="agent-role">{agent.role}</div>
              <p className="agent-desc">{agent.description}</p>

              <div className="agent-tech-chips">
                {agent.technologies.map((t, idx) => (
                  <span key={idx} className="tech-chip">
                    {t}
                  </span>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {/* Core Engineering Design Decisions */}
      <div className="section-title-row" style={{ marginTop: '2rem' }}>
        <h3>Core Architectural Principles</h3>
      </div>

      <div className="principles-grid">
        <div className="principle-card">
          <h4>1. Offline-First Heuristic Reliability</h4>
          <p>
            When local Ollama or GPU runtimes are unavailable, SentinelAI falls back to deterministic
            regex and rule-based extractors so triage workflows remain available in heuristic mode.
          </p>
        </div>

        <div className="principle-card">
          <h4>2. Auditable Mathematical Scoring</h4>
          <p>
            Risk scores (0-100) are computed deterministically from weighted signal contributions and
            confidence levels, not invented by generative models, keeping every score traceable to
            extracted evidence records.
          </p>
        </div>

        <div className="principle-card">
          <h4>3. Non-Autonomous Human Governance</h4>
          <p>
            SentinelAI is a decision-support tool and never executes automated legal or financial
            sanctions. Authorised analysts review and confirm findings before promoting entities to
            the live watchlist.
          </p>
        </div>
      </div>
    </div>
  );
}

export default ArchitecturePage;
