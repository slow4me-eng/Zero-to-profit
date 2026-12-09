# Autonomous Agent Economy - Design

This document records the next-stage direction for ZERO TO PROFIT. It belongs to this
repository only; it is unrelated to the Gota-mobile game project.

## Product direction

Build a persistent autonomous earning organisation rather than a chatbot that only
suggests ideas. A root agent continuously discovers opportunities, evaluates them,
prepares work, learns from measured outcomes, and allocates verified profits. When
an agent demonstrates repeatable positive results, the system may create a specialised
child agent with its own isolated budget, mission, memory, metrics and (in a later
phase) separately controlled wallet.

The objective is to grow from zero using legitimate, measurable earning activity.
Research leads, token points, estimated rewards and model-generated claims are not
income. Only money actually received and supported by evidence counts as realised
revenue.

## Current implementation (as inspected)

- Persistent root agent and specialist role definitions exist in `app/agents.py`.
- Agent runs, lineage events and verified run economics are stored in SQLite.
- A child can currently be created as a **virtual agent** from verified growth
  capital, subject to a minimum parent-retained balance.
- The worker automatically checks reproduction readiness after a research cycle.
- Wallet integration is deliberately dormant: no private keys, wallet connection,
  signing or blockchain transfers are implemented.
- Research, task preparation and external execution remain distinct. The owner
  verifies opportunities and approves external actions.
- The current dashboard exposes agent lineage and reproduction readiness.

These are implemented foundations, not proof that the agent is earning money or
that autonomous wallet operations work.

## Target architecture

### 1. Root agent and specialist agents

The root agent owns the overall objective and allocates work. Specialist agents
should have narrow missions, for example:

- Paid-work scout: AI evaluation, QA, translation, user testing and freelance work.
- Security scout: legitimate bug bounties and paid security testing within published scope.
- Product/build agent: creates small useful deliverables and prototypes.
- Distribution agent: researches compliant ways to reach potential customers.
- Crypto-rewards scout: evaluates no-deposit rewards and other crypto opportunities
  only when their expected value and risk compare favourably with safer work.
- Quality/risk auditor: independently checks sources, eligibility, costs, claims,
  deliverables and proposed transactions.

Each agent needs a persistent identity, parent ID, mission, strategy, memory,
budget, run history, evidence, and measured economics. Agents must not be allowed
to invent their own revenue or mark an unpaid reward as profit.

### 2. Success-gated reproduction

A successful agent may propose a child copy specialised for a different opportunity.
Reproduction must be gated by verified realised profit, not by a model's confidence
or an unconfirmed token balance.

Before creating a child, the allocator must:
1. Confirm the parent has positive verified net results over a configurable
   observation window.
2. Reserve enough capital for the parent to continue operating.
3. Allocate a small, explicit child budget from available growth capital.
4. Enforce a maximum number of agents and total operating spend.
5. Record the parent-child lineage and the reason for reproduction.
6. Start the child in a sandbox with a distinct mission and isolated data scope.
7. Compare the child's results against the parent and stop unproductive agents.

A child should inherit the tested agent package and approved configuration, not
unreviewed arbitrary code changes or secrets. Reproduction creates a new isolated
worker identity; it must not recursively create unlimited copies.

### 3. Wallet phase - later, opt-in

Wallet support is a future capability, not part of the current implementation.
When deliberately enabled, each funded agent should use a separate wallet or
accounting sub-wallet with a strict budget. Never place a seed phrase or raw private
key in prompts, source code, logs, environment files committed to Git, or agent
memory.

Required controls before any live transaction support:
- Owner-controlled initial funding; no automatic access to the owner's main wallet.
- Separate wallet per agent and clear parent/child budget accounting.
- Transaction allowlists and chain/token allowlists.
- Per-transaction, daily and lifetime spending caps.
- Explicit approval for withdrawals, transfers to new addresses, contract
  interactions, token approvals, bridging, leverage and any irreversible action.
- Read-only monitoring by default; signing handled by a dedicated signer or
  wallet provider with narrowly scoped permissions.
- Simulation and testnet validation before mainnet use.
- Independent transaction simulation, destination checks and risk review.
- Emergency pause, revocation and wallet isolation.
- Complete append-only audit trail for proposals, approvals, signatures,
  transactions, fees and realised outcomes.

The agent must never be able to increase its own limits, change the allowlist,
disable the pause control, or grant itself broader signing permissions.

### 4. Learning and self-improvement

Agents may analyse their own performance and propose changes to prompts, strategies,
tools or code. Proposed changes should be versioned, tested in a sandbox, evaluated
against a baseline and approved before deployment. An agent must not rewrite the
live application or its own security controls without review.

Measure outcomes such as verified revenue, costs, net profit, time to payout,
success rate, repeatability, refund/chargeback rate and risk. Prefer repeatable
positive net results over exciting but unverified upside.

### 5. Opportunity lifecycle

Use a traceable lifecycle:

`discovered -> source_checked -> eligibility_checked -> cost_checked -> approved ->
prepared -> owner_approved -> submitted -> completed -> payout_verified`

A lead may be rejected or expired at any stage. The agent can research and prepare
work automatically, but external submissions, purchases and financial actions
remain approval-gated until a separately reviewed permission model exists.

## Phased implementation plan

1. **Foundation - current:** persistent root identity, agent roles, run records,
   opportunity research, durable memory, manual ledger and virtual reproduction.
2. **Measured specialists:** execute isolated specialist research jobs, compare
   outcomes, add budgets and stop/retire rules.
3. **Sandboxed replication:** package a proven agent version and create a child
   worker with a bounded budget, isolated memory and explicit lineage.
4. **Wallet monitoring:** connect read-only wallet balances and transaction
   monitoring; no signing or spending.
5. **Restricted testnet transactions:** implement a separate signer, allowlists,
   caps, simulation, audit logs and emergency pause; test only with test funds.
6. **Limited live wallet pilot:** only after security review and explicit owner
   opt-in, with very small caps and manual approval for every outgoing transaction.
7. **Evidence-based scaling:** increase budgets or agent count only after sustained,
   independently verifiable positive net performance.

## Non-goals and hard boundaries

- No guaranteed-income claims or fabricated profit.
- No unlimited self-replication or unbounded compute/API spending.
- No access to the owner's primary wallet or seed phrase.
- No autonomous withdrawals, unrestricted transfers, leverage or blind contract
  approvals.
- No scams, phishing, spam, market manipulation, pump-and-dump loops, or evasion
  of platform rules.
- No mixing this agent project with Gota-mobile or any game codebase.

## Definition of success

The project is successful when it can repeatedly discover a real opportunity,
verify the terms, prepare a useful deliverable, obtain owner-approved completion,
record an independently evidenced payout, calculate true net profit, and use only
a bounded share of that profit to fund a measured next experiment or isolated
specialist agent.
