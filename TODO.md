# ASCII Mech Game — TODO

Living backlog. Reconstructed from source TODOs, README and review of 74acacd. Priority order is proposed, not a previously confirmed roadmap. No fresh test run has been performed.

## Next: validate recent tactical systems
- [ ] Run full unittest suite and record baseline.
- [ ] Play seeded raid matches; inspect enemy orders, logs and presence heat maps.
- [ ] Verify debug terrain reveal cannot change AI knowledge or presence scores.
- [ ] Audit radar evidence: signature and movement detail should match detection quality.
- [ ] Audit artillery requests and other AI targeting for hidden destruction/removal information.
- [ ] Test order precedence among recall, reinforcement, attacks, retreat, patrol, recon and explicit player orders.
- [ ] Test presence search destinations across rivers, bridges and inaccessible regions; consider route-aware scoring if needed.
- [ ] Profile presence cache invalidation and search cost on 100/200/300 maps with active combat and radar.

## AI development
- [ ] Balance simultaneous team objectives across eligible squads (ai-team-planner).
- [ ] Expand squad-leader assessment and per-mech tactical orders (ai-squad-leader, ai-orders).
- [ ] Reconcile temporary combat signals with shared visibility-limited threat assessment (ai-threat).
- [ ] Validate stale/unseen-area search and remove obsolete TODOs only after confirming coverage (ai-search).
- [ ] Design faction doctrine: risk tolerance, terrain preferences, radar discipline and morale.
- [ ] Continue extracting specialized systems from ai.py where useful.

## Combat and content
- [ ] Design and implement direct-fire area weapons when suitable content is authored.
- [ ] Reconcile explosion terrain-effect TODO with existing payload/effects behavior.
- [ ] Design pilot levels, skills, certifications and their mechanical effects.
- [ ] Design recoverable mechs/wrecks, towing, capture, ownership transfer and pilot rescue; existing retrieval mission is strategic only.

## Campaign and persistence
- [ ] Define campaign loop and mission progression.
- [ ] Design save/load format and compatibility strategy.
- [ ] Expand mission types and content once their rules are agreed.

## Performance and maintenance
- [ ] Profile and optimize city/base placement candidate scans.
- [ ] Review whole-map visibility, radar-clear and effect scans.
- [ ] Expand automated coverage for tactical interactions and seeded scenarios.
- [ ] Reconcile stale terrain-rendering and other inline TODO comments.
- [ ] Keep README controls, DESIGN.md and this backlog synchronized with implemented behavior.

## Recently implemented (not a claim of fresh verification)
- [x] Shared enemy-presence estimates and coordinated patrol searches (74acacd).
- [x] Renewed artillery support in equal/losing combat (fb169b7).
- [x] One-squad reinforcement requests (c19d1df).
- [x] Visual-contact base defense recall (57483b0).
- [x] Bridge-aware routing and team-wide raid hold tracking (2d47188).
- [x] Free waiting and exhausted-leader catch-up (b3a66e7).
- [x] Connected patrol walks and stable garrison assignments (1c66167).

## Workflow
Before implementing, confirm scope and relevant design rules. Add regression tests for changed behavior, run available checks, and update this backlog and DESIGN.md as appropriate. Record any unverified behavior or remaining blockers. Keep proposed features separate from confirmed requirements.
