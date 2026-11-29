# 🎯 01 · Problem Framing & Product Requirements

Defines target users, canonical metrics, acceptance criteria, and analytical limitations.

## 📦 Artifacts
```text
docs/01-problem-framing/
├── AGENTS.md             # Domain scope, I/O, rules, DoD
├── problem-statement.md  # PF-01 — question, personas, UC-01 trend, UC-02 anomaly, scope
├── requirements.md       # PF-02 — FR / NFR targets and traceability
└── limitations.md        # PF-04 — living caveat register (L-xx)

contracts/
└── metrics.yaml          # PF-03 — canonical metric dictionary (M-xxx)
```

## 🐾 Workflow
1. Lock personas, decisions, and `UC-01`/`UC-02` criteria in `problem-statement.md`.
2. Define `M-xxx` formulas and `min_sample` floors in `contracts/metrics.yaml`.
3. Set FR/NFR targets in `requirements.md` and check feasibility against `contracts/sources.yaml`.
4. Track data/method caveats in `limitations.md` (`L-xx`) and validate `docs/04-dashboard/spec.md`.
