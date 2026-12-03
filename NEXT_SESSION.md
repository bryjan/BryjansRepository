# Next session notes

## Current handoff

### Phase 1 — Finish information integrity (2026-12-03)

**Starting point:** The repository records 323 passing tests, including seeded Raid regression coverage. Debug fog separation, radar recency, artillery last-reported targeting and team goal distribution are recorded as completed. Preserve these changes. This handoff is a source-audit checklist, not a claim that every historical defect still exists.

**Invariant:** Simulation resolution may access true battlefield state; AI decisions and player-facing intelligence may use only legitimate local or received observations. Debug rendering must never grant simulation knowledge.

Work in this order:

1. **P0 — Observation-based contact API.** Audit `mechgame/radar.py` contact_position, contact_details, remember_contact and report generation; `mechgame/ai.py` target selection, leader destinations, weapon range/DPS, armor and force estimation; and `mechgame/coordination.py` observed fixes, group strength and attack planning. Reuse existing observation records; eliminate live-position fallbacks and unobserved armor, limb, equipment, speed or condition reads. No observation means no exact fix. Use conservative estimates for unknown attributes; retain timestamps and uncertainty. Actual combat resolution may still use true state.
2. **P0 — Lost contacts and hidden removal.** Audit `ai.py`, `coordination.py` and `fire_support.py` for filtering or canceling based on unseen destruction, abandonment, extraction or entity removal. Retain last legitimate report until confirmed, expired or superseded under existing rules. Preserve already-fixed artillery timing and last-reported targeting.
3. **P0 — Intelligence sharing.** Verify local versus received contact access respects `shareData` and `receiveTeamData`; disconnected units must not acquire new shared observations. Do not implement the full future EWAR system in this task.
4. **P1 — Radar evidence.** Verify detection-quality limits for classification, signature, heading and speed; newer weaker observations update location without erasing stronger classification evidence under existing rules. Audit cache invalidation if needed.
5. **P1 — Ejection guidance.** Audit player suggestions and AI decisions for hidden threat reads. Actual post-ejection survival resolution may use real threats; guidance may not.
6. **Regression tests.** Add deterministic tests for no contact, weak contact, stale contact, unseen enemy movement/damage/removal, legitimate reacquisition, sharing disabled, and artillery/coordination with lost contact. Compare identical seeded runs with debug fog on/off for AI decisions, presence scores and routes; preserve scenario-granted terrain knowledge and ensure terrain-only reveal does not reveal unseen units. Prefer paired worlds with identical observations but different hidden enemy state; decisions should match until new legitimate evidence arrives.
7. Run `python -m unittest discover -s tests`, record actual results and update TODO.md with verified fixes and remaining issues. Interactive seeded Raid runs and fresh benchmarks remain pending. Do not mark the whole audit complete solely because the existing suite passes.

**Scope:** Fix and test information integrity first; defer new ambush mechanics, broader doctrine, CSV migration and campaign integration. After P0 integrity, prioritize order precedence, coordinated concentration/outmatched behavior and the Phase 1 AI ambush backlog. Keep changes incremental and preserve current playable scenarios.

See [TODO.md](TODO.md#phase-1-audit-findings--source-review-of-f15e591), [DESIGN.md](DESIGN.md) and [README.md](README.md). Exact implementation details are left to the Codex session after inspecting current code.

## Earlier tactical snapshot

- The demo match is a Sensor Lancer and Bastion against two Kestrels.
- Radar supports sustained scans (`r`) and one-turn pulses (`p`), shares radar
  contacts with the squad, and refreshes only when a radar source changes.
- The fire menu defaults to the nearest tracked target. It can change weapon,
  target contacts or coordinates, and aim at a limb for one extra AP.
- Mech (`st`) and squad (`sq`) reports show condition, damaged modules, and
  ammunition. The player can switch among controllable units through `sq`.
- The map frame scales with the tactical window. `o` then `w` changes that
  window during a match. The demo no longer asks for map dimensions at launch.
- Rectangular-map fixes use positions as `[x, y]` and storage as `map[y][x]`.
  Spawning, movement, coordinate input, map drawing, and projectile paths now
  follow that rule.
- Reusable mech, part, and module factories belong in `mechgame/catalog.py`.
  The scenario itself belongs in `mechgame/content.py`.
- Combat implementation is split into `mechgame/entities.py` (live mechs and
  sensing), `mechgame/mechs.py` (blueprints, parts, weapons, and modules), and
  `mechgame/teams.py` (squads and teams).

## Suggested next work

1. Add deterministic tests for rectangular maps: spawning, movement at each
   edge, coordinate targeting, and diagonal projectile paths.
2. Replace older camel-case APIs with snake-case APIs gradually, retaining
   wrappers only until external scripts no longer use them.
3. Decide the next terrain and sensor rules: passive radar, terrain signatures,
   and how radar range should be communicated to players.
4. Add a reproducible demo seed or scenario-selection menu once gameplay is
   stable enough to compare balance changes reliably.

## Important conventions

- Positions are `[x, y]`; access a map cell with `map[y][x]`.
- A larger radar signature is easier to detect. Detection threshold is
  `400 - signature`, with terrain and distance reducing radar power.
- Module stat arrays are ordered `[destroyed, damaged, intact]`.
- Catalog factories must return new objects; combat damage must never change
  the templates used by later matches.
