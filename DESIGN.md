# ASCII Mech Game — Design

Status: living document reconstructed from the repository at 74acacd (2026-11-29). Existing behavior is distinguished from proposed principles. Earlier conversation-only decisions are not recovered.

## Vision
A terminal-based, turn-based mech tactics game emphasizing terrain, incomplete information, squad coordination and combined arms. Python 3.10+. See README.md for controls and setup.

## Confirmed campaign vision
- The player's organization is a mercenary corps in the military sense, not a corporation. Most factions are corporations, but not all.
- Campaign means the replayable mercenary mode throughout this project unless explicitly qualified.
- A more narrative-driven campaign is a distant possibility, outside current development scope.
- At campaign start the player chooses a faction, providing a unique starting scenario, campaign effects and unlocks.
- Exact faction identities, effects, unlock conditions and ongoing faction relationships remain undecided.
- The main game combines tactical map decisions with broader decisions in a persistent campaign mode.
- Mech and pilot losses can be permanent; tactical decisions must weigh those losses against mission objectives.
- Campaign mode includes research and contract decisions.
- Narrative is lightweight, delivered through descriptions and guides rather than requiring a heavily scripted story.
- Exact research mechanics, contract structure, recovery rules, economy and campaign progression remain open.

## Confirmed campaign economy
- The player operates a mercenary corps.
- Campaign progression is contract-based and turn-based.
- Contracts are randomly rolled and may be skipped.
- Recurring pilot salary expenses depend on the number of pilots.
- Recurring mech upkeep depends on the number and classes of available mechs.
- Each campaign turn begins with salary and upkeep payments, followed by review of randomly generated contracts and management of research, roster and equipment.
- Accept a contract or skip the turn. If deployed, resolve the tactical battle and process rewards, damage and permanent losses before advancing.
- Skipping advances the campaign turn, allowing research and repairs to progress while recurring expenses remain payable. Contract rerolls are not free.
- Exact rates, research and repair durations, contract generation and financial failure rules remain open.

## Confirmed contract reputation and intelligence
- The mercenary corps has separate reputation values for each mission type and each other contract-issuing faction.
- Better contract intelligence must be unlocked.
- Contract intelligence must be truthful: uncertainty is represented by wider ranges of possible conditions, not incorrect information.
- Improved intelligence narrows uncertainty while remaining consistent with actual contract conditions.
- Contract availability is gated by both reputation for the relevant mission type and reputation with the issuing faction.
- Exact reputation thresholds, intelligence unlock mechanisms, intelligence fields, difficulty scaling and numerical ranges remain undecided.

## Confirmed research and technology access
- Research combines internal faction-specific research and external acquisition of technology/access.
- The corporation researches the unique research tree of its starting faction.
- External unlocks can be earned by retrieving a required quantity of a particular mech frame.
- Good reputation with another faction can grant temporary access to mechs.
- Distinguish earned unlocks from reputation-dependent temporary access.
- Research costs, prerequisites, durations, recovery thresholds, access thresholds and consequences of losing access (including treatment of already-owned equipment) remain undecided.

## Confirmed mech inventory and acquisition
- Campaign mech inventory tracks quantities by size class, not individually persistent mech designs.
- Specific mech types are selected at deployment from available design unlocks and class inventory.
- Class 2 mechs can be purchased directly.
- Class 3 mechs can be purchased when a friendly faction has the necessary capability.
- Faction unlocks can enable internal construction of larger mechs; functionally, construction uses the same acquisition abstraction as purchasing.
- Avoid individual mech inventory micromanagement to suit the ASCII interface.
- Surviving mechs return to their class inventory pool; damaged mechs require repairs before becoming available for deployment.
- Track operational and under-repair quantities by class rather than persistent individual component damage between missions.
- Destroyed and unrecovered mechs are permanently deducted from inventory.
- Repairs cost both credits and campaign turns, proportional to damage sustained. Downtime allows repairs to progress.
- Exact repair formulas, scheduling, deployment configuration details, costs and access restrictions remain open.

## Confirmed pilot persistence and progression
- Pilots are individually persistent characters with identity, experience, skills, certifications, health, salary and combat history.
- Deployment is pilot-first: select a pilot, then choose from mech designs that the pilot is qualified to operate, the corps has access to, and the operational class inventory can supply.
- Pilots begin with personality traits and may acquire additional traits during after-action resolution.
- Acquired traits are semi-random and influenced by events experienced by that pilot during battle.
- On ranking up, the player selects and pays for skills and certifications; these may also affect recurring pilot salary.
- Permanent pilot loss removes accumulated individual progression.
- Exact rank thresholds, trait effects and probabilities, skill trees, certification prerequisites, training costs, salary modifiers and health/recovery rules remain open.

## Confirmed personality and leadership
- Pilot personality traits influence autonomous tactical decisions as well as mechanical performance where appropriate.
- Many traits should combine benefits and drawbacks; purely beneficial or detrimental traits are acceptable, particularly earned traits.
- Squad leader skills improve combat assessment by reducing the natural variance in the existing assessment system, without granting hidden information.
- Leadership also shifts the collective personality and behavior of the squad, influencing individual pilots' tendencies. A capable leader can encourage a cautious pilot to push further.
- Individual personality remains relevant under leadership influence.
- Exact trait definitions, assessment variance formulas, leadership influence strength and interaction with orders remain open.

## Confirmed command hierarchy
- The player acts as their own team commander; there is no separate persistent player commander character, stats or progression.
- AI team-level decisions are governed by faction AI decision-making rather than an individually identifiable or tracked commander entity.
- Individual pilot and squad leader personality and progression remain relevant at their respective tactical levels.
- Specific faction doctrine parameters and their interaction with team planning remain open.

## Confirmed battle scale
- Intended maximum battle size is 20 mechs per side (40 total).
- Use a flat deployment count limit, starting at six mechs for the player and upgradeable toward 20.
- Deployment capacity upgrades occur during campaign progression, not during tactical battles.
- Tactical reinforcements are permitted, subject to the overall 40-mech battle cap.
- The 40-mech cap counts simultaneously active mechs, not cumulative participants. Destroyed mechs free active capacity for reinforcements.
- Destroyed mechs should impose minimal ongoing simulation cost; retain necessary wreck and after-action data without active-unit processing.
- Player access to tactical reinforcements must be unlocked.
- Reinforcement sources include corporate reserve mechs and pilots, allied faction assistance, and enemy reinforcements. Enemy reinforcements must be consistent with disclosed contract intelligence.
- Exact unlock requirements, arrival rules, interaction with initial deployment capacity and per-side reinforcement allocation remain open.
- This is a deployment limit, not a confirmed limit on corps inventory or pilot roster size.

## Confirmed battlefield recovery
- Recovery occurs both during tactical battles and in after-action resolution.
- The player controls the battlefield at match end when all enemy forces have withdrawn or been destroyed.
- With battlefield control, automatically recover all abandoned mechs and surviving ejected pilots.
- Recovery yields depend on the condition of recovered mechs and pilots; recovery does not guarantee an operational mech.
- Without battlefield control, mechs must be physically retrieved during the mission to be recovered.
- Without battlefield control, ejected pilots have mission-type-dependent probabilities of dying, returning or becoming lost.
- Recovered mechs in good condition can contribute to both technology unlock progress and class inventory, with a study period required.
- Recovered mechs in poor condition contribute only to technology unlock progress, not usable class inventory.
- No mutually exclusive choice between research and inventory recovery is required.
- Exact condition thresholds, study duration, repair interaction, retrieval mechanics, pilot outcome probabilities and the long-term status of lost pilots remain open.

## Confirmed endgame and narrative transition
- The mercenary campaign endgame is triggered by achieving one of the final research unlocks.
- The player chooses either to rebel against the solar system's main government or to eliminate all factions opposing that government.
- The chosen path presents a series of difficult missions.
- This endgame transition is also the intended starting point of the future, more narrative-driven campaign; that expanded narrative campaign remains outside current development scope.
- Exact research triggers, mission sequences, faction identities, victory conditions and post-endgame play remain open.

## Confirmed setting and technology
- The game takes place in a fictional solar system, not our own.
- The setting strikes a middle ground between grounded and speculative science fiction.
- Logistics and resource constraints remain meaningful despite advanced technology.
- Energy beam weapons and comparable speculative technologies fit the setting.
- System geography, faction identities, technological limits and specific logistical abstractions remain open.

## Confirmed mech customization scope
- Full mech customization is an eventual optional feature for players who wish to engage with it.
- All development should preserve compatibility with future full customization, but implementing the feature is the final development priority.
- Preserve modular part compatibility, reusable design factories and class-based campaign inventory; avoid hard-coding tactical behavior to preset design identities where practical.
- Preset deployment remains the baseline; exact customization interface, intermediate customization features, unlock requirements and equipment accounting remain undecided.

## Confirmed mech class balance
- A typical mech should be capable of handling approximately three typical mechs one size class below it.
- A larger mech should be more cost-efficient than three mechs of the immediately smaller class, while requiring only one pilot and one deployment slot.
- Larger classes are intentionally powerful progression rewards, not merely sidegrades.
- Specialized smaller mechs can punch above their class under favorable tactical conditions, such as a Lancer closing to melee range.
- Preserve meaningful situational counters rather than requiring equal effectiveness across classes.
- Exact cost metrics, combat benchmarks, matchup conditions and numerical balance remain open; the three-to-one relationship is a design target, not a guaranteed outcome.

## Confirmed tactical logistics
- Weapons and abilities currently have limited charges; battlefield resupply should be supported where useful for the mission type.
- Resupply may be provided by specialized logistics mechs or off-map support.
- Off-map support and resupply availability may depend on campaign unlocks and mission type.
- Exact replenishable resources, supply capacity, delivery rules, costs and unlock requirements remain open.

## Confirmed additional mission types
- Diversion: create a diversion by inflicting damage on enemy forces.
- Destroy Target: locate and destroy a particular strategic enemy mech.
- Fire Support: support an allied AI team fighting an opposing AI team by providing artillery support while protecting the player's own forces.
- Exact damage thresholds, target identification, extraction requirements, support scoring, allied AI coordination and victory/failure conditions remain open.
- Previously proposed mission types beyond existing implemented scenarios remain candidates pending confirmation.

## Confirmed contract reward structure
- Contract success criteria and reward structures depend on the individual contract.
- Rewards may scale with the degree of success rather than being exclusively binary.
- Fixed rewards and binary success conditions remain valid where appropriate.
- Exact scoring metrics, payment thresholds, partial success rules and bonus formulas remain open.

## Confirmed faction relationships
- Factions have predetermined mission types against particular other factions; these patterns generally remain fixed.
- Taking contracts improves relations with the issuing faction and reduces relations with the opposing faction.
- Early campaign play should allow the player to balance friendly and hostile relationships.
- Consecutive missions against a particular faction progressively worsen its relationship with the corps and reduce its contract offerings.
- Hostile relationships primarily cost access to faction support and associated unlock opportunities, and may result in fighting that faction during the endgame.
- Exact reputation changes, consecutive-contract modifiers (if any), recovery rules, hostility thresholds and endgame relationship effects remain open.

## Confirmed campaign difficulty and failure
- Reputation earned by completing a mission type unlocks harder and more lucrative contracts of that type.
- Reputation in one mission type does not increase difficulty in unrelated mission types.
- No campaign completion deadline or time-driven difficulty escalation; recurring corps expenses still apply.
- Outright campaign failure should be relatively difficult to reach; ordinary mission losses should generally be recoverable setbacks.
- Campaign failure occurs through failing the endgame or exhausting mechs/pilots and money such that recovery is no longer viable.
- Exact reputation thresholds, difficulty distributions, financial recovery options and endgame failure conditions remain open.

## Confirmed pilot recruitment and initiation
- All factions share the underlying baseline pilot recruitment system; faction-specific pilot differences come from available training and upgrades rather than distinct baseline profiles.
- Recruitment presents a randomly generated list of prospective pilots.
- Research unlocks more recruitment options, better pilots and more information about recruits.
- New recruits almost always begin with an Uninitiated trait that imposes a debuff.
- Uninitiated persists until the pilot survives their first combat or completes multiple successful missions.
- Upon qualifying, Uninitiated is replaced by a random trait; a failed mission makes a negative replacement trait more likely.
- Exact training catalogs, recruitment refresh timing, costs, information fields, debuff effects, qualifying combat definition, successful mission count and replacement trait probabilities remain open.

## Confirmed pilot experience
- Pilots use a universal experience pool for rank progression rather than separate discipline-specific experience pools.
- Mission participation provides baseline experience, with a modifier based on mission success.
- Pilots who receive damage during a mission earn an additional experience bonus.
- Faster progression for combat pilots is acceptable given their greater exposure to risk.
- Exact experience amounts, success modifiers, damage bonus formulas and rank thresholds remain open.

## Confirmed pilot progression limits
- Pilot progression is limited to encourage specialization.
- Rank 6 is the highest pilot rank.
- Pilots have a maximum of ten skill and certification courses; two courses per rank-up remains the provisional allocation.
- Pilots may have at most three personality traits, with no duplicate traits.
- Exact course allowance is provisional; starting rank, course prerequisites, unused course allowances and trait replacement at capacity remain open.

## Confirmed conditional trait acquisition
- Trait acquisition can be mandatory or optional.
- Mandatory traits must be acquired, replacing an existing trait when the pilot is at the three-trait limit.
- Optional traits may be declined.
- The three-trait limit and prohibition on duplicate traits remain in effect.
- Exact mandatory triggers, replacement selection rules and optional trait acceptance mechanics remain open.

## Confirmed pilot injury and recovery
- Injured pilots receive a randomly determined recovery duration measured in campaign turns.
- Injured pilots cannot deploy until recovered.
- Upgrades reduce the maximum possible recovery duration.
- Keep injury management simple, without requiring injury severity categories or deployment penalties for injured pilots.
- Exact injury triggers, recovery duration ranges, upgrade effects and recovery costs remain open.

## Confirmed research management
- Internal research has three separate branches: Mechs, Intel and Management.
- One project may be active per branch at a time, allowing three concurrent projects.
- Research often costs credits; projects may complete instantly or require several campaign turns.
- Research progresses even when the player skips a contract.
- Some research projects require deploying a prototype mech, after which the player chooses one of two possible variants.
- Exact branch contents, costs, durations, prototype testing requirements, consequences of prototype loss and permanence of variant choices remain open.

## Confirmed research exclusivity
- Mutually exclusive research choices are rare; most research is non-exclusive.
- Exclusive choices primarily occur through prototype mech variant selection, with occasional exceptions possible elsewhere.
- Exact exclusive projects and variant choices remain open.

## Confirmed campaign resources
- Credits are the sole general-purpose campaign currency.
- Recovered technology is tracked as progress toward specific unlock requirements, not as spendable currency.
- Mech inventory, persistent pilots, reputation and research progress remain separately tracked.
- Do not introduce separate campaign currencies for fuel, ammunition, raw materials or research points; abstract relevant expenses into credits.
- Tactical ammunition and ability charges remain meaningful during battles.

## Confirmed contract availability
- Standard contract offerings are randomly rolled each campaign turn.
- Some contracts persist across turns, including lost pilot recovery missions.
- Upgrades can increase the number of contracts offered or allow a contract to remain available the following turn.
- Exact offering counts, persistence conditions, retention mechanics and upgrade branch assignments remain open.

## Confirmed lost pilot recovery missions
- Consolidate all currently lost pilots into one persistent recovery mission rather than separate missions per pilot.
- A lost pilot has a three-campaign-turn grace period; after three turns without retrieval, the pilot has a 50% chance of becoming permanently lost each campaign turn.
- Permanently lost pilots are no longer recoverable.
- Track elapsed time separately for each lost pilot.
- Exact turn-processing order, rescue objectives, placement and partial recovery mechanics remain open.

## Confirmed deployment organization
- The overall deployment limit is the only restriction on squad size and squad count.
- Players freely organize deployed mechs into squads, including single-mech squads and mixed-class compositions, and assign squad leaders.
- Players may designate squads as AI-controlled or manually controlled before deployment.
- At least one squad must start under player control, consistent with the existing tactical manual-control requirement.

## Confirmed deployment placement
- Fixed initial deployment is the norm to keep setup simple.
- Initial spawn locations depend on mission type.
- Players can choose tactical reinforcement arrival locations.
- Exact spawn generation, eligible reinforcement arrival locations and placement restrictions remain open.

## Confirmed off-map support
- Off-map support capabilities vary substantially by faction.
- Off-map support is very limited, and most capabilities must be unlocked.
- Do not assume a universal support catalog or equivalent capabilities across factions.
- Exact support types, unlock requirements, usage limits, costs and mission availability remain open.

## Confirmed faction scope
- The setting contains at most eight factions; three playable starting factions are planned for the initial scope, with a fourth deferred.
- Develop faction identities individually.
- Exact faction identities, political relationships and playable faction selection remain open.

## Faction 1 — The Magnate Confederacy (TMC)
- Interstellar corporate confederacy founded and funded by the galaxy's largest corporations to keep interstellar communication safe, stable and profitable.
- Its mandate includes enforcing standards, policing, maintaining interstellar contact and shipping, and mediating corporate conflicts that threaten stability.
- In the game's solar system, TMC has deteriorated into an aristocracy.
- Local TMC recently repelled a large-scale invasion.
- Retooling for large-scale combat operations (LSCO) and growing incompetence have contributed to local systemic instability.
- TMC is not a playable starting faction but issues contracts.
- Every other faction must have a defined stance toward TMC.
- TMC fields solid, cost-efficient mechs and relies heavily on artillery.
- Its doctrine is inflexible and inefficient at deploying and fighting small forces.
- Highly specialized squads can leave TMC vulnerable in chaotic situations.
- Exact mech catalog, doctrine parameters, contract preferences, political structure details, invasion origin and individual faction relationships remain open.

## Faction 2 — Knights Fortuna
- First playable faction and potential primary development focus; some of its mech designs already exist in the game.
- Openly anti-corporate rebellious faction founded by former TMC special forces; Knights Fortuna is not a corporation.
- Specializes in smaller mech classes and intelligence.
- Led by the romantic Lady Gawain, who fights for independence from TMC and all corporate overlords.
- Lady Gawain personally pilots Lancer mechs; this is primarily lore, with a possible direct appearance as an endgame opponent.
- Anti-corporate ideology puts Knights Fortuna at odds with nearly all other factions.
- Knights Fortuna cannot lease external mech designs or purchase mechs from other factions.
- Knights Fortuna can develop its own larger mechs and acquire enemy designs through battlefield recovery.
- Its faction mech research primarily focuses on rearming noncombat mech platforms.
- Internally developed larger mechs should generally be inferior conventional combat platforms or highly specialized designs, potentially with unique abilities such as covert underwater traversal.
- High-quality conventional combat mechs must primarily be obtained through enemy recovery.
- Class 2 Knights Fortuna mechs often sacrifice survivability and are relatively inexpensive losses if unrecovered.
- Knights Fortuna pilots and doctrine generally accept tactical risks but favor ejection when necessary.
- Knights Fortuna offers optional basic SERE (Survival, Evasion, Resistance and Escape) training to all recruits from the lowest pilot ranks, improving the odds of pilots returning and consuming one of the ten maximum skill/certification slots.
- Intelligence is a defining strength in both campaign and tactical gameplay: better starting contract intelligence, earlier advanced Intel research, specialized reconnaissance mechs and sensors, off-map reconnaissance support, and improved battlefield assessment through pilot training.
- Electronic warfare (EWAR) is a secondary capability, not a major faction strength.
- Exact acquisition rules, recovery thresholds, mech catalog, ejection thresholds, SERE effects, training catalog, research projects and support limits remain open.

### Knights Fortuna starting scenario and progression
- Starts without Class 3 mechs; an early Class 3 unlock is available but is not a substantial combat upgrade.
- All faction Class 2 unlocks are top-of-the-line designs.
- Higher-class internal designs are improvised, retooled civilian mechs, potentially with unique capabilities.
- Building a competent pilot pool and supporting upgrades is generally a better early investment, but research priorities remain the player's choice.
- Covert reinforcement capability is unlocked early in a minimal initial state.
- Exact starting roster, credits, research costs and initial reinforcement capacity remain open.

### Knights Fortuna off-map support
- When calling covert reinforcements, the player selects available reserve pilots and mechs from a restricted reinforcement design catalog; upgrades expand eligible designs. Normal deployment eligibility does not automatically confer reinforcement eligibility.
- Covert reinforcements are the faction's defining support ability. Upgrades increase reinforcement quantity and eligible mech class, capped at Class 3. Existing battlefield capacity and selectable arrival rules apply.
- Drone-delivered resupply drops provide ammunition and light repairs.
- Limited map-wide EWAR affects all entities, including friendly forces; most faction EWAR capabilities are mounted on mechs.
- A callable scout drone has limited energy and can be shot down.
- Exact unlocks, charges, arrival restrictions, repair amounts, EWAR effects and drone statistics remain open.

## Confirmed reinforcement arrival rules
- Reinforcements are exceptional rather than typical and may occur as mission events.
- In most cases the player receives advance announcements of reinforcement arrival locations and estimated forces; Intel upgrades improve estimate precision.
- Ordinary reinforcements arrive and must wait a turn before acting.
- Knights Fortuna covert reinforcements are announced and initially have a three-turn arrival delay.
- Knights Fortuna covert reinforcements may deploy from any map edge, never the battlefield interior.
- Knights Fortuna covert reinforcements arrive on their own turn and may act that same turn.
- Exact turn timing, ordinary reinforcement delays, announcement visibility to opposing teams and edge placement restrictions remain open.

## Contract specialization
- Starting faction specialization does not bias mission-type offer frequency.
- Mission-type offer frequency develops through the player's contract choices and resulting mission-type reputation.
- Players may deliberately pursue mission types outside their faction's natural military strengths, including combat-focused Knights Fortuna campaigns.
- Existing faction relationship rules remain applicable to contract issuers.

### Knights Fortuna economy and endgame
- Knights Fortuna follows standard economic rules without inherent economic modifiers.
- Cheaper pilot recruitment and training are potential balancing adjustments only if playtesting demonstrates a need due to the faction's larger pilot pool requirements.
- Knights Fortuna may only choose the rebellion endgame path; the pro-TMC path is unavailable.

## Faction 3 — Reinhard's Privateers
- Second playable faction.
- Pirate organization that grew during the greater system-wide war.
- Previously performed favors for TMC and now seeks legitimacy.
- Both endgame paths are available: officially support TMC or overthrow it, at the player's choice.
- Named after faction leader Reinhard.
- Specializes in highly specialized Class 3 mechs with surprising and varied abilities.
- Features unique mech designs with an aggressive, reckless design philosophy.
- Intended to be the least serious faction in terms of mech design.
- Starts with access to one understated, general-purpose Class 3 mech.
- Better, less eccentric combat platforms must be procured through leasing or battlefield capture.
- Pilots are more willing to continue fighting in severely damaged mechs rather than eject only in close engagements against similarly compromised enemies; otherwise normal survival considerations apply. Decisions use available battlefield assessments rather than hidden enemy state.
- Battlefield recovery and salvage, field engineering, and demolition are defining faction strengths. Exact recovery bonuses, engineering capabilities, demolition mechanics and associated research and training remain open.
- Leadership details, procurement, doctrine, training, support, economy and exact mech catalog remain open.

### Reinhard's Privateers — provisional mech concepts
- Candidate Class 2 concept: oversized cone-firing scatter cannon effective against multiple Class 2 or smaller targets; lacks passive radar detectors.
- Candidate Silent Running mode: toggleable silent movement, reduced maximum AP, half radar signature and +1 energy generation.
- These are provisional concepts, not committed mech designs or starting loadouts. Names, exact designs and numerical details are deferred until catalog development.

### Reinhard's Privateers — Economy
- Standard economic rules apply; no inherent faction-specific economic modifiers.

### Reinhard's Privateers — Battlefield recovery
- Recovery upgrade paths include salvage efficiency (usable recovery in worse condition), technology extraction (more research progress), rapid battlefield retrieval, and refurbishment (reduced restoration costs and downtime).
- The starting general-purpose Class 3 mech has mech retrieval as its special ability.
- Exact upgrade values, retrieval mechanics and starting mech design remain open.

### Reinhard's Privateers — Field engineering
- Battlefield repairs can fully restore damaged or completely disabled components.
- Repair capacity is finite; indefinite repairs are not possible.
- Exact repair allocation, costs, delivery methods, training effects and campaign repair benefits remain open.

### Reinhard's Privateers — Off-map support and intelligence
- Weak intelligence gathering is a faction weakness, making effective placement of wide-area bombardment difficult.
- One-time heavy bombardment with wide area of effect, potential fires and residual pockets of smoke.
- Similar wide-area smoke-only bombardment.
- Callable swarm of fast remotely operated Class 1 quadrupeds resembling powder kegs, capable of self-destruction.
- Exact support unlocks, smoke and swarm availability, damage, control mechanics and deployment limits remain open.

## Faction 4 — Covert paramilitary (name pending)
- Third and final playable starting faction for the initial scope.
- Paramilitary secretly established by local TMC to develop electronic warfare (EWAR) technology while preserving plausible deniability if investigated by the greater TMC outside the solar system.
- Greater TMC forbids EWAR technology, including within its own forces.
- Secretly works for local TMC.
- Generally scrappy and technologically underdeveloped except for exceptionally strong EWAR.
- Name, leadership, mech class specialization, procurement, training, support, economy and endgame options remain open.

## Current gameplay
- Mechs have modular hulls, helms, legs, weapons and equipment; damage, ammunition, AP, MP, energy and role readiness affect effectiveness.
- Teams contain squads with leaders. Manual control and delegated AI coexist; at least one surviving friendly squad remains manual. Explicit player orders are retained.
- Procedural terrain includes roads, bridges, tunnels, rivers, mountains, forests, settlements and bases. Coordinates are [x,y]; map storage is [y][x].
- Visual and radar contacts, passive radar, sounds and unknown-source damage inform shared intelligence. Explored terrain is distinct from current observation.
- Direct fire and delayed artillery support multiple payloads. Flight times use match rounds, not squad handoffs. Smoke, fire, chaff and scouting flares affect the battlefield.
- Formation movement uses a 10-tile leader range, five-tile nearest-teammate limit and three-tile off-road minimum spacing; road columns relax minimum spacing. Waiting is free but does not advance rounds.
- AI patrols, ambushes, attacks, retreats, reinforcement and artillery support coexist with standing orders. One reinforcement helper is requested for unfavorable or roughly equal engagements (90% force threshold); unrenewed requests expire after two rounds.
- Presence estimates use 5x5 regions, observation snapshots, three movement steps per round, 12-round evidence lifetime, 64 evidence records per team and 0.82 per-round strength decay. Scores are suspicion, not probabilities. Normal patrols search distinct suspected regions when the team is out of combat.
- Raid Military Base is a key integration scenario: randomized map of at least 100x100, two attacker squads and three defender squads, fixed guard and road patrols. The briefed base footprint is known. Occupy it through the enemy response, then extract survivors or eliminate opposition. Eliminating defenders before the hold completes fails the raid objective. Visual detection within 20 tiles of the base triggers persistent defender recall; radar alone does not.
- Battles resolve when a team has no active mechs. After-action reporting includes damage, losses and objectives.

## Architecture
- main.py / mechgame/runner.py: entry point, scenario setup and command loop.
- match.py: match state, round progression and resolution.
- entities.py / mechs.py / catalog.py: live entities, equipment and reusable content factories.
- teams.py / ai.py: team and squad state, planning, movement and combat.
- coordination.py / recon.py / presence.py / reinforcements.py / fire_support.py / ambush.py: specialized tactical systems.
- world.py / terrain.py / stamps.py / patrols.py / formation.py / travel.py: terrain, routes and movement.
- radar.py / artillery.py / effects.py: sensing, indirect fire and terrain effects.
- raid.py / missions.py / objectives.py: mission setup, objectives and support requests.
- commands/ / ui/: command handling and terminal presentation.
- tests/: regression tests; scripts.benchmark_maps: map profiling.

## Proposed design guardrails (subject to user confirmation)
- AI decisions should use observed or legitimately shared information, not hidden live enemy state.
- Debug overlays should not change simulation decisions or intelligence.
- Preserve player control, distinct mech roles, meaningful terrain and resource constraints.
- Keep order precedence explicit; emergency behavior and mission-specific rules should be tested against standing and player orders.
- Prefer specialized modules and reusable catalog factories over scenario-specific duplication.
- Use deterministic seeded tests for simulation changes; profile before expanding map sizes.
- Record new confirmed design decisions here and actionable work in TODO.md.

## Future scope, not yet specified
Campaign implementation, persistence, pilot progression, faction doctrine, recovery/capture and broader mission types are unfinished. Detailed rules and priorities require user confirmation; do not infer them from this document.

## Verification
Run `python -m unittest discover -s tests` and, for scaling changes, `python -m scripts.benchmark_maps --sizes 100 200 300`. This document is based on static inspection, not a fresh test run.
