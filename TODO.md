# ASCII Mech Game — Development backlog

## Codex handoff — debug fog verification (2026-12-03)

- [x] Verified that the local implementation separates the `f` display override from team terrain knowledge. The `v` control still uses its own unseen-unit reveal flag.
- [x] Ran the full automated baseline. All 323 tests passed, including debug terrain reveal regression coverage.
- [ ] Add a seeded comparison of AI decisions, presence scores, and routes with debug fog on and off. Cover scenario-granted terrain knowledge and verify that terrain-only reveal leaves unseen units hidden.

See [NEXT_SESSION.md](NEXT_SESSION.md#current-handoff) for remaining contact-integrity work. The AI ambush development objectives are tracked under Phase 1.

Living implementation backlog. DESIGN.md defines intended game rules; README.md documents current playable behavior. This file tracks implementation, defects, verification and dependencies. The ten phases below reflect the agreed roadmap; ordering within phases is a proposed implementation sequence. Phases may overlap when dependencies warrant it.

Status: [ ] outstanding or unverified. [x] implemented or verified as stated. The tactical game is playable and the strategic campaign remains a separate prototype.

## Development log — 2026-12-02 session

Completed documentation and planning:
- [x] Reorganized TODO.md into the ten-phase roadmap (11d335d).
- [x] Consolidated confirmed design decisions in DESIGN.md (f15e591).
- [x] Completed initial tactical AI source audit and recorded findings (edce932).
- [x] Defined information-integrity implementation sequence and initial debug-visibility acceptance criteria.
- [x] Run the full automated suite, including seeded regression coverage.
- [ ] Complete interactive seeded Raid playthroughs.
- [ ] Implement information-integrity corrections; no gameplay changes were made in this session.

## Session checkpoint — 2026-12-03

- [x] Recorded Codex verification of display-only debug fog and the 323-test baseline; radar recency, artillery last-reported targeting and team goal distribution are recorded as completed in the audit below.
- [x] Confirmed AI ambush development is tracked explicitly in Phase 1; retain existing linked ambush infrastructure.
- [ ] Next: complete observation-based AI contact integrity, then verify debug-on/off equivalence and hidden destruction handling. Follow with order precedence, coordinated concentration/outmatched behavior and ambush development before broader campaign work.
- [ ] Interactive seeded Raid runs and fresh performance benchmarks remain outstanding. The recorded test run has not been independently repeated in this documentation session.

## Immediate priorities
- [x] Consolidate confirmed design decisions in DESIGN.md. Clarified that basic SERE requires a free qualification slot under the standard capacity rules. The full unittest suite ran and all 323 tests passed.
- [ ] Finish Phase 1 P0 observation-based contact integrity; verify debug-on/off simulation equivalence, radar evidence and hidden destruction handling. See the [current handoff](NEXT_SESSION.md#current-handoff).
- [ ] Validate order precedence, coordinated concentration and outmatched behavior; develop AI ambushes on the same observation-based foundation.
- [ ] Complete seeded interactive Raid validation, search/routing checks and fresh performance benchmarks.
- [ ] Migrate existing catalog to CSV without changing gameplay (Phase 2).
- [ ] Generalize mission setup and result evaluation, then connect one Raid or Assault contract to the campaign (Phases 3–4).
- [ ] Reach a repeatable, saveable Knights Fortuna campaign loop before expanding factions or content.

## Phase 1 audit findings — source review of f15e591

The original audit was source-only because checkout access was unavailable. The full suite now passes 323 tests, including seeded Raid regression coverage. Interactive Raid playthroughs and fresh benchmarks remain open.

Prioritized source findings:
- [x] P0 — Keep debug terrain reveal display-only and preserve scenario-granted terrain knowledge.
- [ ] P0 — Establish observation-based contact interfaces for AI force estimation, movement, targeting/armor/condition, and support/coordination. Remove hidden live position fallbacks and unauthorized state reads; test low-quality and lost contacts.
- [x] P0 — Launch artillery support on the caller’s turn and use last-reported coordinates when contact disappears outside observation.
- [x] P1 — Update radar coordinates on equal or weaker returns while retaining the strongest classification for the round.
- [ ] P1 — Complete order-precedence coverage for recall, reinforcement, explicit orders, and emergency responses. Team goals already spread across eligible squads and reassignment preserves squad-local orders.
- [ ] P1 — Extend outmatched skirmish and withdrawal doctrine. Combined attacks already use observed group strength, muster or launch from current positions, and approach predicted locations.
- [ ] P2 — Reproduce search selection across rivers and inaccessible regions; consider route-aware scoring without costly per-region full paths.
- [ ] Verify existing automatic squad leader succession after destruction, ejection and extraction; it is already implemented in refresh/removal paths. Squad qualification effects and temporary comms leadership remain future work.
- [ ] Generalize existing Raid completion: current implementation requires extraction or clearing enemy after occupation; agreed objective success independent of force survival. Preserve universal battle termination and implement opposing-side semantics for allied forces.
- [ ] Audit ejection suggestions separately from actual outcomes: outcome probability may legitimately depend on real local threats, but player/AI decision guidance must not disclose unseen enemies.

No gameplay changes made in the audit. Findings are source-level unless specifically marked as isolated reproductions; runtime impact/priority must be validated with the full suite and seeded matches.

## Phase 1 — Tactical combat foundation

### Baseline and correctness
- [x] Run full unittest suite (`python -m unittest discover -s tests`). Latest result: 323 passing.
- [ ] Play seeded raid matches; inspect enemy orders, logs and presence heat maps.
- [x] Verify debug terrain reveal leaves shared terrain knowledge untouched.
- [ ] Audit radar evidence: signature and movement detail should match detection quality.
- [ ] Audit artillery requests and other AI targeting for hidden destruction/removal information.
- [ ] Test order precedence among recall, reinforcement, attacks, retreat, patrol, recon and explicit player orders.
- [ ] Test presence search destinations across rivers, bridges and inaccessible regions; consider route-aware scoring if needed.
- [ ] Profile presence cache invalidation and search cost on 100/200/300 maps with active combat and radar.

### AI and tactical systems
- [ ] Prioritize squad turn order by role so sensor-heavy squads act first and artillery squads act last.
- [ ] Add a Bombardment role based on equipped high-volume, low-accuracy launchers. Give players and AI a shared Area Bombardment fire mission that previews a fixed footprint, validates full salvo costs and friendly safety, and launches immediately through the existing shell-impact system. Have AI choose areas from clustered or uncertain observed contacts.
- [x] Balance simultaneous team objectives across eligible squads.
- [ ] Expand squad-leader assessment and per-mech tactical orders (ai-squad-leader, ai-orders).
- [ ] Reconcile temporary combat signals with shared visibility-limited threat assessment (ai-threat).
- [ ] Validate stale/unseen-area search; remove obsolete TODOs only after confirming coverage (ai-search).
- [ ] Implement coordinated concentration against superior enemy forces and skirmish/withdrawal behavior when substantially outmatched.
- [ ] Continue extracting specialized systems from ai.py where useful; expose reusable doctrine parameters.
- [ ] Generalize battle termination by opposing side, including allied AI forces and disabled occupied mechs; keep mission success separate.
- [ ] Enforce active mech limits and extraction edges; verify existing automatic squad leadership succession and extend as needed.
- [ ] Implement physical abandoned-mech recovery, towing/capture and extraction; reconcile ownership and field control.
- [ ] Implement battlefield resupply and field repair foundations.
- [ ] Reconcile explosion terrain-effect TODO with existing payload/effects behavior.
- [ ] Implement direct-fire area weapons when suitable content is authored.
- [ ] Implement shared communications/EWAR, deployable entities and specialized movement as required by Phase 7; avoid delaying the first campaign loop for faction-specific features.

### AI ambush development
Existing staging and linked ambush infrastructure should be extended, not replaced. Prioritize after P0 observation integrity and alongside coordinated attack/order-precedence work. Proposed development objectives; exact behavior and doctrine remain open.
- [ ] Improve ambush site selection using legitimately known terrain, presence estimates and reachable concealed positions.
- [ ] Develop concealment, radar discipline and detection avoidance.
- [ ] Expand coordinated multi-squad ambush assembly, engagement timing and target prioritization.
- [ ] Develop abort/relocation when compromised and post-engagement pursuit, withdrawal or regrouping.
- [ ] Expose faction-specific ambush doctrine through reusable parameters.
- [ ] Add seeded regression scenarios for single/linked ambushes, order conflicts, contact loss, compromised positions and information integrity; verify no hidden enemy data influences decisions.

Exit criterion: existing scenarios remain playable, critical tactical correctness issues are resolved, and regression tests cover the shared systems needed by the first campaign mission.

## Phase 2 — CSV content architecture and modding
- [ ] Define versioned CSV schemas for mechs, parts (hulls, helms, legs, weapons), modules, ammunition, abilities and relationships; extend to factions, squad templates and other content as implemented.
- [ ] Separate immutable content definitions from mutable tactical instances; preserve stable catalog IDs and existing create_mech/create_part/create_module interfaces.
- [ ] Implement typed loading, export and round-trip validation; migrate all five current designs and their dependencies without changing behavior.
- [ ] Register reusable programmed capabilities and configurable parameters; do not execute arbitrary code from CSV.
- [ ] Support editable official files and separate custom content packs with deterministic ID overrides; document precedence and dependencies.
- [ ] Reject invalid packs atomically, including dependent invalid packs; report filename, row, field and reason. Define safe behavior for invalid official data.
- [ ] Store validated content snapshots in campaign saves; new campaigns use current content, existing campaigns use their snapshots.
- [ ] Test missing references, duplicate IDs, incompatible parts, malformed fields, overrides, independent instances and export/reimport equivalence.
- [ ] Document CSV authoring and restoration of default content; verify standalone offline distribution in Phase 9.

Exit criterion: current catalog loads from CSV and behaves equivalently, valid custom additions/overrides work, invalid packs fail safely.

## Phase 3 — Standard missions and objectives
- [ ] Introduce common mission setup, objective progress, outcome and structured result interfaces; retain existing skirmish and raid test scenarios.
- [ ] Generate fixed contract force compositions from faction squad templates and ForceCost; use actual generated costs for rewards, include planned reinforcements, exclude off-map support.
- [ ] Fix offer-time terrain preset/size, force composition, support and reward; generate actual map on acceptance; implement eligible deployment edges and objective knowledge.
- [ ] Generalize objective evaluation independent of battle termination; support success/partial/failure and proportional rewards.
- [ ] Raid: generalize existing base hold to one or more designated areas; no additional extraction requirement for objective success.
- [ ] Assault: remove opposing force; use as alternative first campaign integration mission.
- [ ] Raid Defense: prevent target occupation; proportional protection.
- [ ] Defense: remove opposing force with defender preparation and orders.
- [ ] Diversion: cumulative damage as percentage of total enemy force health; finalize thresholds/reinforcement handling.
- [ ] Destroy Target: designated mech destruction, proportional rewards.
- [ ] Search and Destroy: locate and neutralize designated targets; withdrawal insufficient.
- [ ] Fire Support: allied AI force, player damage-based payment and allied outcome modifier.
- [ ] Retrieval: physically recover and extract designated abandoned/disabled mechs.
- [ ] Reconnaissance: visually identify required enemy force percentage; radar alone insufficient.
- [ ] Special persistent pilot rescue: integrate Phase 5 missing-pilot lifecycle, search behavior and extraction/field-control objective.
- [ ] Add planned/unexpected variations, faction briefings, terrain eligibility and objective-specific regression tests.
- [ ] Keep Escort and Breakthrough deferred.

Exit criterion: reusable mission framework and all ten standard missions plus special rescue implemented and tested; first Raid/Assault integration may proceed before the rest are complete.

## Phase 4 — Persistent campaign and management
- [ ] Connect contract acceptance and deployment to tactical match construction; return structured results to campaign exactly once; abandoned battles restore last save without consequences.
- [ ] Replace prototype company-strength scaling with mission-type reputation difficulty; implement faction relationships, issuer frequency, hostility streaks, contract retention and unique mission-type offers.
- [ ] Separate class inventory counts, upgradeable hangar capacities, active deployment limits and design access; validate pilot-first deployments and squad organization.
- [ ] Implement faction-specific starting state, operational costs, credits, permitted debt, acquisition/resale/scrapping and defeat conditions.
- [ ] Implement repair costs, cheapest-first automatic funding, one-turn repairs, full upkeep for damaged mechs and free between-mission consumable replenishment.
- [ ] Resolve field control, salvage eligibility, research extraction and inventory overflow; do not treat enemy-held fields as player-controlled.
- [ ] Implement campaign turn advancement/skip, recurring expenses before repairs, financial forecast and consolidated turn/AAR history.
- [ ] Implement autosave on management entry, one manual slot, export/import, atomic writes, version validation, overwrite confirmations and content snapshots; no midbattle saves.
- [ ] Add stable pilot IDs independent of editable names; migrate deployment and result references.
- [ ] Test complete campaign loop, accounting, debt, defeat, abandonment, saves and result application.

First playable milestone: a Knights Fortuna campaign can select a contract, deploy actual roster, fight, apply rewards/losses/repairs, advance, save and undertake another contract. Complete remaining features incrementally.

## Phase 5 — Pilot progression and personnel management
- [ ] Implement ranks 1–6, XP thresholds, promotion and qualification capacities; rank 6 stops XP.
- [ ] Implement instant paid skills/certifications, prerequisites, retraining and salary effects; no training tokens or rank gates beyond capacity.
- [ ] Implement recruitment pool refresh, recruitment upgrades, roster capacity, instructor qualification inheritance and retirement.
- [ ] Implement experience-based traits, Uninitiated, trait conflicts and replacement decisions; apply effects to manual and AI pilots.
- [ ] Implement injuries, recovery durations, ejection outcomes, missing pilots, rescue contract lifecycle and permanent loss.
- [ ] Implement personnel archive, cumulative pilot/corps statistics and mission history links.
- [ ] Generate AI pilots by role, difficulty and doctrine using shared qualification rules.
- [ ] Test availability, salaries, XP, qualification limits, retirement, instructor expiry, rescue and permanent losses.

## Phase 6 — Research, intelligence and procurement
- [ ] Implement shared and faction-exclusive research projects in Mechs, Intelligence and Management; identical shared costs/durations/prerequisites/benefits.
- [ ] Implement prerequisite-only progression, one active project per branch, upfront funding, suspension/resume, completion-triggered exclusivity and idle warnings.
- [ ] Implement full visible research tree, progress and immediate benefits (next-turn where appropriate).
- [ ] Implement independent Force, Objective, Terrain and Support Intelligence categories; accurate ranges narrow with research; objective effects mission-specific; terrain is probability of full reveal.
- [ ] Implement permanent design unlocks through research/recovery and temporary reputation-based access; external purchase and lease premiums, class restrictions and faction exceptions.
- [ ] Implement management capacity upgrades and faction-specific support upgrades; no general tactical intelligence research bonuses.
- [ ] Test funding, exclusivity, prerequisites, intel truthfulness, access revocation and procurement restrictions.

## Phase 7 — Factions and catalog expansion
- [ ] Implement data-driven faction definitions, starting scenarios, relationships, research availability, procurement, AI doctrine and squad templates; allow custom playable/nonplayable factions.
- [ ] Develop Knights Fortuna first: reconnaissance, covert reinforcement, SERE and restricted procurement.
- [ ] Develop Reinhard's Privateers: recovery, field engineering, demolition, bombardment and explosive deployables.
- [ ] Develop Stability Defense Inc.: EWAR, countermeasures, infantry/fireteams, wheeled carriers and support.
- [ ] Develop nonplayable TMC, Vector Electronics, Sherman Metallurgical and Biological Weapons; reuse common mechanics and implement faction-specific exceptions.
- [ ] Implement team-level off-map support, usage allowances, delays and AI mission-defined availability; no generic player-requested reinforcements.
- [ ] Implement scripted conventional reinforcements and KF covert arrival rules; enforce active caps.
- [ ] Expand class/design catalog through CSV; balance roles, ForceCost and operating costs; preserve meaningful tradeoffs.
- [ ] Test custom factions, faction restrictions, doctrine, support and deployable interactions; keep eighth faction reserved.

## Phase 8 — Branching endgame and campaign conclusion
- [ ] Implement single optional endgame research unlock; no mandatory broad progression requirements.
- [ ] Implement permanent commitment to eligible path; KF rebel-only, other playable factions eligible for both paths.
- [ ] Implement preset branching mission tree (approximately three missions per run), unique briefings, fixed forces, modest rewards and normal intelligence.
- [ ] Branch on player choices and mission outcomes; partial success may lead to harder preset encounters; minimum success failure ends campaign.
- [ ] Prevent skipped turns and ordinary contracts after commitment; retain management between missions.
- [ ] Implement definitive victory/defeat, narrative epilogues and statistical summary; reserve canonical/mostly canonical ending for future narrative campaign planning.
- [ ] Test all branches, failure thresholds, save/resume and terminal states.

## Phase 9 — Performance, verification and polish
- [ ] Profile and optimize city/base placement candidate scans.
- [ ] Review whole-map visibility, radar-clear and effect scans.
- [ ] Run map and presence benchmarks (100/200/300 maps; up to 40 active conventional mechs plus bounded deployables); record seeded baselines.
- [ ] Expand automated coverage for tactical interactions and seeded scenarios; test campaign integration and content packs.
- [ ] Reconcile stale terrain-rendering and other inline TODO comments.
- [ ] Balance mission rewards, force generation, economy, faction capabilities and AI using playable campaigns.
- [ ] Improve terminal UX, documentation and error handling; keep README controls, DESIGN.md and this backlog synchronized.
- [ ] Build and test standalone offline package with bundled CSVs, custom content directory, save import/export and default-content restoration.

## Phase 10 — Full mech customization (conditional)
- [ ] Assess feasibility after core campaign is stable.
- [ ] If approved, implement component selection, compatibility validation, design persistence, access restrictions and interface using the same catalog and capability architecture.
- [ ] Test customized designs, balance, save snapshots and mod interoperability.

## Previously implemented (not freshly verified)
- [x] Shared enemy-presence estimates and coordinated patrol searches (74acacd).
- [x] Renewed artillery support in equal/losing combat (fb169b7).
- [x] One-squad reinforcement requests (c19d1df).
- [x] Visual-contact base defense recall (57483b0).
- [x] Bridge-aware routing and team-wide raid hold tracking (2d47188).
- [x] Free waiting and exhausted-leader catch-up (b3a66e7).
- [x] Connected patrol walks and stable garrison assignments (1c66167).
- [x] Stable-ID Python catalog and fresh-object factories; CSV migration outstanding.
- [x] Strategic campaign prototype with pilot records, offers, deployment selection and versioned JSON save; tactical handoff and agreed campaign rules outstanding.

## Workflow
Before implementing, confirm scope and relevant DESIGN.md rules. Keep proposed technical details separate from confirmed requirements. Preserve working scenarios; add regression tests, run available checks, and record results and blockers. Mark tasks complete only when implemented; record verification separately. Update DESIGN.md when design changes, TODO.md when implementation status changes, and README.md when playable behavior changes.
