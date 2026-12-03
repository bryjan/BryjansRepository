# ASCII Mech Game — Design

Status: consolidated confirmed high-level design for the initial replayable mercenary campaign. This is the intended design, not a claim of implementation. TODO.md tracks implementation and verification; README.md documents playable controls. Where specific values or implementation details are not settled, they remain open.

## Vision and scope

- Terminal-based, turn-based mech tactics emphasizing terrain, incomplete information, squad coordination, combined arms and persistent strategic decisions. Python 3.10+.
- Campaign means the replayable mercenary mode, not the future more narrative-driven campaign. The player commands a mercenary corps in the military sense; most factions are corporations, but not all.
- A fictional solar system, middle ground between grounded and speculative science fiction; energy beams are plausible, logistics and resources meaningful. Narrative primarily through descriptions, briefings and guides.
- Choose a playable faction with a unique starting scenario, inherent capabilities, access and research. Losses of pilots and mechs can be permanent. No time-driven difficulty escalation or campaign deadline.
- Seven factions initially exist in every campaign, three playable: Knights Fortuna, Reinhard's Privateers, Stability Defense Inc. The eighth faction is reserved; fourth playable faction deferred. Unselected playable factions exist independently with AI doctrines, relationships and contract opportunities. The player's own faction never issues contracts to the player; Biological Weapons never issues contracts.
- Full mech customization is optional and last in development priority. Preserve modular construction and capability-based behavior; preset designs and class-based inventory are baseline.

## Campaign loop, economy and management

- Start with faction-specific fixed credits, class inventory, available designs, pilots (ranks, qualifications and traits), relationships, capacities and support. No research projects completed; inherent starting capabilities do not require research. Initial contracts and recruit candidates generated normally. No recurring expenses charged at campaign creation.
- Management: review contracts, deploy or skip, manage research, pilots, repairs and equipment. On battle completion process structured results, payments, damage, casualties and recovery, then advance the campaign turn. Skipping advances research and repairs and incurs recurring expenses. No free rerolls. Ordinary contracts and skip unavailable after endgame commitment.
- Credits are the sole general-purpose currency. Recovered technology counts toward individual unlocks, not spendable currency. No strategic fuel, ammo or material inventories.
- Deployment has a flat per-design credit cost (e.g. cheap/cost-effective/expensive), charged on initial deployment and reinforcement selection. No duration, movement, ammunition or energy surcharges; replenish consumables fully at no additional cost between missions. No refunds for unused ammunition.
- Salaries depend on pilot rank, skills and certifications; rank and class certifications cause the largest increases. Mech upkeep depends on class and counts all owned mechs including damaged ones. Calculate recurring expenses at turn advance from current roster/inventory, without prorating. Pay recurring expenses before funding repairs on turn transition.
- Deployment, reinforcement deployment, salaries and upkeep may incur debt. No interest, penalties or credit limit. Recruitment, purchases/construction, training, research and repair funding require full available credits. Existing forces can undertake contracts while in debt.
- Forecast current credits, individual pilot/instructor salaries, mech class count/unit upkeep/total, total expenses and projected credits; distinguish funded/unfunded repairs. Negative balance warning is nonblocking.
- Ordinary failure should generally be recoverable. Campaign defeat when there are no usable pilots (injured count, missing do not; instructors are retired from combat) or no mechs, and no money to recover; exact handling of edge cases should be validated. Endgame mission failure also ends campaign.
- After-action report: objective outcome, reward, initial/reinforcement deployment expenses, required repairs, total expenditures, net result, casualties, recoveries and relevant combat statistics; avoid double-charging expenses already paid. Turn summary includes research/repair completions and pending repairs, injury recoveries, missing losses, instructor retirements, salaries/upkeep and balance.
- Retain unlimited compact chronological turn summaries and AARs; no detailed tactical logs, snapshots or replay in campaign saves. Corps cumulative informational statistics: contracts by outcome, credits earned/spent, enemies destroyed, friendly mechs lost and personnel casualties.

## Inventory, acquisition, repair and recovery

- Own quantities by class, not individually persistent mech designs/components. Select a pilot first, then a design with access, certification and operational class inventory. Separate inventory capacity per class (upgradeable) from tactical deployment cap and pilot roster cap. Track operational and damaged quantities.
- Class 2 normally directly purchasable; Class 3+ requires a friendly faction capable of supplying the class or internal manufacturing unlock. Knights Fortuna cannot buy externally or lease. Purchases and internal construction instantaneous, same inventory abstraction, no production queues.
- Permanent design access through internal research or required quantity of particular recovered frames. Reputation-dependent external access is temporary: losing threshold revokes access, restoring reputation restores access; permanently unlocked designs and owned class inventory unaffected.
- External procurement and design leasing have separate thresholds, generally increasing with class; universal percentage external purchase premium over internal construction, universal percentage leasing premium on deployment cost only. No upfront/recurring license, repair or upkeep premium. Permanent unlock removes leasing premium.
- Operational mechs may be sold immediately for a fixed percentage of internal manufacturing cost for their class, regardless of acquisition source. Damaged mechs cannot be sold; can be scrapped immediately whether funded or not, no proceeds or refund, removing slot/upkeep/repair obligation.
- Damage produces repair cost proportional to damage sustained times design base repair cost, applicable discounts afterward. Damage aggregation formula open. Automatically fund cheapest pending repairs first whenever credits permit, including after new income; no manual priority or reserved funds. Once fully paid, each repair completes on the next campaign turn. No simultaneous repair limit. Unfunded damage remains unavailable and incurs full upkeep. Faction cost discounts possible, not duration reductions.
- Destroyed and unrecovered owned mechs are permanently lost. Surviving extracted/secured mechs return to inventory, damaged ones repaired. Recovered eligible enemy mechs enter inventory without acquisition cost, normal repair/upkeep/cap. If capacity exceeded, keep best-condition eligible mechs first; sell excess at standard resale, retain tech progress, report credit proceeds in AAR.
- Physical recovery during battle and after-action. Battlefield control means no hostile forces remain, not merely that one team remains. With control, automatically secure abandoned mechs and surviving ejected pilots. Without control, mechs must be physically recovered and extracted; ejected pilots have outcome probabilities.
- Recovered good-condition frames may provide both technology progress (study period) and usable class inventory; poor-condition frames provide technology only. No forced choice. Exact thresholds/study duration/towing implementation open.
- Ejected abandoned mech remains inert with condition, ammunition and equipment; vulnerable, recoverable by either side, frees active slot, cannot be repaired back into operation during same battle (even Privateers). A disabled mech with pilot aboard still counts active and can be repaired and resume combat.

## Contracts, reputation and force generation

- Separate reputation by mission type and issuing faction. Difficulty depends on mission-type reputation, not company strength, time, starting faction or research. Higher reputation unlocks higher ForceCost ranges, favors offers near the upper range while allowing easier contracts. No displayed difficulty rating; judge intelligence and mission type. Success (especially harder missions) increases mission-type reputation; failure lowers it; partial often neutral, sometimes small gain/loss. Mission-type reputation also directly affects payout for otherwise identical contracts.
- Faction relations affect issuer frequency and access, not base payment (SDI exception). Success increases issuer relations, failure reduces them, partial varies; strategic importance may affect gains. Opposing faction loses reputation regardless of outcome, normally smaller than issuer gain. Consecutive hostility against each faction accelerates loss; unrelated contracts neither increase nor reset streak. Completing a contract for that faction resets streak but does not restore lost reputation. At permanent hostility threshold, no more offers from that faction and no normal contract recovery.
- Factions have predetermined patterns of mission types against others. Starting faction does not bias mission-type offer frequency; player choices/mission-type reputation drive specialization. Initial mission-type reputation and per-type ForceCost ranges are common across playable factions; starting faction relations are lore-based.
- Fixed number of standard offers per turn, upgradeable via Management. No duplicate mission types in one offer list even with different issuers. A retention upgrade allows selecting one standard offer to retain next turn, repeatable indefinitely by selecting again; retained offer counts toward capacity/uniqueness and retains original force, reward, intelligence and terrain. Permanently hostile issuer withdraws it. Special persistent rescue is separate.
- Full AI force composition fixed when offer generated, including planned scripted reinforcements; select pre-authored faction squad templates by required roles and shared ForceCost, essentials first then appropriate squads. Budget soft; last squad may slightly exceed target. Use actual generated force, not target budget. All AI faction designs available, no difficulty gate/class restrictions; difficulty primarily force size, AI pilot quality grows slower. Pilot skills/traits not counted in ForceCost.
- Reward rises with actual enemy ForceCost; allied ForceCost reduces reward at a lower rate than enemy cost increases. Include planned allied/enemy reinforcements even if prevented or never arrive. Exclude off-map support. Objective-specific payment and partial success rules apply; casualties don't directly dock pay unless force protection is itself the objective.
- Offer fixes eligible terrain preset (equal probabilities within mission's list), map size (primarily mission type and participating ForceCost), force, support, objective brief and reward; generate actual map on acceptance. Six current presets: Temperate Frontier, Badlands, Mountain Pass, River Basin, Super City, Open Steppe.
- Briefing available during contract selection; faction-specific narrative templates, issuer/opponent, strategic purpose, objective, payment, intelligence, preset/size, known support. Planned/unexpected variants where sensible affect preparation, intelligence, squads, deployment and support, not objective rules.
- Deployment preview may show map information legitimately known, objective and eligible deployment areas only. Automatically place squads near edge; certain missions let player choose eligible edge, others fixed. No initial enemy contact. Extraction any map edge except enemy deployment edge; individual mechs can extract independently, retain damage, free slots, cannot return that mission.

## Intelligence

- Four independent campaign categories. All information truthful, incomplete at low quality, narrower accurate ranges at higher quality.
- Force Intelligence: combined strength/composition; maximum shows exact allied/enemy designs, counts and ForceCost, not squad organization, deployment positions or pilot qualifications.
- Objective Intelligence: mission-specific effect; some missions gain no benefit. Define individual effects during implementation. Objective location may be exact, approximate or unknown independently of terrain knowledge.
- Terrain Intelligence: probability of revealing entire terrain map; maximum guaranteed, no partial reveal progression. Does not reveal units or provide live surveillance. Preset and map size always known.
- Support Intelligence: at maximum all enemy off-map capabilities, uses and upgrades, not exact activation timing or targets. No dedicated automatic tracking of enemy uses.
- No personnel intelligence category or enemy squad starting positions, even approximate. No general team-wide tactical intelligence research bonuses; tactical intelligence arises from equipment, qualifications and existing systems.

## Mission objectives and battle completion

- Match only ends when all active mechs of one opposing side are gone (destroyed, abandoned or extracted). Disabled occupied mechs still count. Multiple teams allied on the same side must be supported. Evaluate objective outcome separately from battle termination; completing an objective does not itself end battle.
- Raid: occupy one or more designated areas with at least one operational friendly mech through the enemy response (one full hold); enemy presence does not prevent it. Secured target stays secured. All/some/none success/partial/failure; proportional target reward; more targets higher reward; no additional force-survival requirement.
- Raid Defense: reverse Raid roles; prevent enemy occupation; proportional targets protected.
- Assault / Defense: remove opposing force from battlefield. Different attacker/defender preparation, deployment and orders, not separate base capture requirement.
- Diversion: cumulative raw damage inflicted as percentage of total enemy force health. No special repair/effectiveness accounting; exact thresholds and reinforcement treatment open.
- Destroy Target: destroy designated one or more enemy mechs outright; proportional payment, more targets higher reward.
- Search and Destroy: low initial intel, few designated targets; neutralize by pilot ejection/death, withdrawal insufficient.
- Fire Support: player supports allied AI fighting enemy AI; payment based on damage personally inflicted (direct fire and artillery equal), multiplier for allied mission outcome; failure still pays damage, allied damage not directly counted.
- Retrieval: recover designated abandoned/disabled mechs physically and extract them. Multiple targets and proportional outcome where appropriate.
- Reconnaissance: visually identify specified percentage of enemy force; radar alone insufficient, destruction not required.
- These ten standard mission types are initial scope. Escort and Breakthrough deferred. Persistent missing pilot rescue is separate. Exact scoring thresholds, mission variations and reward formula coefficients open.

## Pilots and personnel

- Persistent pilot identity, experience, qualifications, traits, health, salary, history. Stable identity independent of editable name recommended for implementation. Player is own commander; no separate persistent commander character. AI team commander is faction doctrine, not tracked individual.
- Universal experience pool; participation baseline, success full XP, partial reduced, failure further reduced, damage received bonus. Ejected survivors get full participation credit; reinforcements only if actually arrive. Missing retain XP, promote upon rescue. No squad leader XP bonus.
- Automatic rank promotion at increasing thresholds, salary increases. Rank 6 maximum, no additional XP/prestige thereafter; traits and statistics continue. Qualification capacity by rank: 1=0, 2=2, 3=4, 4=6, 5=8, 6=10. Recruits with instructor/research-granted initial qualifications have capacity max(rank allowance, initial qualification count), capped ten; allowance persists through retraining until overtaken by rank.
- No training tokens or saved training opportunities. Skills/certifications paid instantly at fixed credit cost independent of rank, injured may train. Higher certifications generally cost more. Class 2 needs no certification; Class 3+ each class cert consumes one slot, generally sequential prerequisites. No equipment qualifications or rank gates other than capacity. Shared skills plus faction-exclusive; advanced skills distinct, research/prerequisites as appropriate, stack with prerequisite skills. Fixed bonuses, no inherent rank combat bonuses; no ForceCost effect.
- All pilots can retrain from start: replace any skill/cert not prerequisite of retained qualifications, pay full new price, no refund, meet normal requirements, salary updates. No Management unlock needed.
- Recruitment shared underlying baseline; differences via upgrades and available training. Prospective pool refreshes entirely every campaign turn including skip. Can hire any number in current pool with money and slots, no replacements until next turn. Upgrades separately improve candidate count, ranks, qualifications, Personnel Assessment (one initial personality trait selected from eligible pool including bad), Basic Training Improvement (some recruits not Uninitiated). Instructor/research changes affect newly generated candidates next turn only. Upfront recruitment fee scales with rank/qualifications.
- Almost all new recruits have Uninitiated debuff until surviving first combat or multiple successful missions; replaced by random qualifying trait, failed mission more likely negative. Personnel Assessment does not remove Uninitiated.
- Maximum three distinct traits. New traits based on actual experience in most recent missions, not arbitrary random after battle; randomness among qualifying traits permitted. Mandatory trait replaces directly conflicting trait first, otherwise free slot or player's replacement choice at cap. Optional may decline. Skills mostly beneficial, traits positive/negative/mixed; primarily mechanical, apply manual/AI, occasional behavioral effects. Exact recent mission window, numerical effects and acquisition triggers open.
- Single upgradeable roster cap includes available, injured and missing employed pilots. Dead and fully retired excluded; instructors separate, no cap and no pilot slot. Injured unavailable for randomly determined turns, research reduces duration, no severity categories or medical fees; salary continues. Missing no salary until recovery and can be declared permanently lost immediately, freeing slot and removing rescue eligibility.
- Retirement permanent. Full retirement stops salary immediately; teaching retirement removes combat eligibility but pays salary for rank number of campaign turns. At most one eligible inherited qualification per generated recruit from active instructors' unique eligible pool, equal chances among unique qualifications, no stacking/duplicate weighting; prerequisites apply. Instructor contribution and salary stop individually at expiry or voluntary full retirement; already recruited pilots unaffected.
- Archive permanently lost, dead and retired personnel with final identity/rank/qualifications/traits/statistics and recruitment/departure turns/reason; instructors separate until full retirement. Cumulative informational stats missions, enemies destroyed, damage dealt/received, ejections and injuries; chronological links to AARs, no duplicate logs or medals.
- AI pilots generated for role, doctrine and difficulty, no persistent progression, use same rank/qualification/trait rules and capacities; prioritize needed class certification.

## Ejection and persistent rescue

- Ejection costs no AP/MP/energy; manually controlled player decides with pilot suggestion, AI pilots choose autonomously based on damage, mobility, threat, doctrine, skills and personality using legitimate information. Ejected pilots not tactical entities.
- Postmission outcome for surviving ejected pilots recovered/missing/killed depends on mission type, location and combat circumstances; field control guarantees surviving pilots return. SERE improves survival and safe return.
- All currently missing pilots consolidated into one persistent special rescue contract, exact known common location, no reward, normal deployment/repair expenses. Reach location with mech then same mech extracts, or eliminate/withdraw all enemies; all surviving missing pilots rescued, no passenger tracking.
- Enemy faction from most recent mission creating missing pilot, randomly generated force no greater than that mission's enemy force; no scaling by rep or missing count. Standard intelligence. Fixed composition across turns/retries; retries restore original enemy force. Newly missing pilots update latest faction/force basis (exact regeneration procedure open). Enemies mostly patrol, few search, initially do not know pilot location. If enemies discover and kill pilots no retry, close when no recoverable pilots; otherwise retry failed rescue.
- Individual three-turn grace, then 50% permanent loss per turn. Rescue restores availability immediately unless injured (remaining recovery duration), salary and retained progression. Missing pilots may be declared permanently lost early.

## Research and technology

- Three branches Mechs, Intelligence, Management; one active project each, three possible concurrent. Shared pool plus faction-specific projects; shared identical cost, duration, prerequisites and benefits. No branch tiers, mandatory branch completion counts or global gates; individual prerequisites only, cross-branch allowed.
- Fully pay upfront, may complete instantly or after fixed campaign turns. No cost/duration reductions. Suspend/switch/resume with funding/progress retained, paused no progress. Prerequisites fully completed. All branches and full faction tree visible from start with costs, duration, dependencies, benefits and progress.
- Completion immediately applies benefit except next-turn systems such as candidate generation. Branch becomes idle, no auto selection; nonblocking warning before advancing.
- Rare exclusive choices (primarily prototype variants, possible cross-branch). Exclusivity at completion, not funding; can fund both but excluded alternatives lose progress/payment. Display exclusions upfront. Some prototype projects require deployment and select one of two variants; details open.
- Management includes roster/class/active deployment capacities, contract slots/retention, recruitment, injury recovery and appropriate support upgrades. Mech design recovery progresses separate specific unlock targets. No general tactical intelligence research effects.

## Tactical scale, leadership and AI

- 20 active conventional mechs per side, 40 total; player starts with six active slots and upgrades to 20. Destroyed/abandoned/extracted free slots, disabled occupied count. Destroyed entities retain necessary wreck/AAR data without costly processing.
- Deployable infantry/fireteams, scout drones and explosive quadrupeds exempt normal slots; no separate global cap, limited by carrier/support capacity. BW Class 1 exempt and limited lifespan; Class 2+ counts normally. Performance to be validated.
- Any squad size/count within active cap, mixed classes or single-mech squads, choose leader and manual/AI control before deployment. At least one surviving friendly squad remains manual. Player explicit orders retained.
- Leader permanently destroyed/abandoned/extracted: next in squad list automatically succeeds. Disabled occupied leader with functional comms retains leadership. Temporary communications loss preserves membership; original priority can resume on restoration (implementation details open). Current leader's squad-wide skills apply to leader and connected members, including single-mech squads. Skills reduce assessment variance without hidden information; leadership influences collective personality without erasing individuals.
- AI concentration: when perceived enemy force exceeds combined two strongest available squads, coordinate most available squads into synchronized attack rather than piecemeal and override ordinary patrol/defense; use legitimate shared intel. If substantially outmatched even concentrated, harass/skirmish, use artillery liberally, withdraw quickly. Conventional factions usually prioritize force preservation over mission, with faction/mission exceptions; BW prioritizes larger organisms. Exact thresholds open.
- A typical mech should handle about three typical units one class smaller and be more cost-efficient while consuming one slot/pilot. Larger classes powerful progression rewards; smaller specialists can punch above size in favorable circumstances. No design universally superior within its own class; tradeoffs. Numerical balance through playtesting.
- Resupply by specialized logistics entities/off-map support; finite tactical ammunition, energy and ability charges, field repair as supported. Exact general resource transfer rules open.

## Communications and electronic warfare

- Sensor disruption (visual/radar), comms disruption (sharing), targeting disruption (accuracy), energy interference (generation), countermeasures (resistance), deception (false contacts). EWAR source/type defines severity (reduction or disable), duration and source detectability (direction/exact/none). General resistance affects all; specific resistance reduces severity or chance of effect. Only strongest effect of same type at once, distinct effects coexist; next strongest resumes when stronger expires. Display affected systems/penalties and alerts where not obvious; source not automatically known.
- Partial comms disruption: connected members coordinate/share, disconnected operate locally; complete loss independent but squad membership preserved. AI disconnected members retain last orders unless extreme risk and assess locally; no new orders. Retain old intelligence, age normally; gather local contacts; automatically synchronize when restored with original timestamps, older does not overwrite newer. Share terrain and relevant estimates.
- Player retains all live intelligence from own mechs regardless of comms; disrupted units cannot target using another's radar contact, manual coordinate targeting possible. Manual control remains unrestricted. BW entirely immune to EWAR. Humans and conventional attack helicopter unaffected by energy interference; susceptibility to other types depends on applicable systems (details open).

## Off-map support and reinforcement

- Faction-specific unlocked player abilities automatically available each mission, limited uses reset per mission, no carryover; team-level activation, no AP/MP/energy/ammo or specific pilot requirement, no extra credit activation cost except reinforcement deployment. Ability-specific targeting, delays and charges. AI allied/enemy support independent, mission-defined (often absent in unexpected battles), use shared effects where practical and legitimate intel.
- No generic player-requestable conventional reinforcements. Scripted conventional allied/enemy forces permitted by mission, advance announcement to opposing side, original deployment edge, cannot act arrival turn, active cap. Planned reinforcements reflected in offer composition/intelligence.
- Knights Fortuna alone has player-requestable covert reinforcements: one request per mission, choose available reserve pilots and eligible designs, ordinary inventory/certification and costs; only if sufficient active capacity already free, reserve capacity until arrival (implementation assumption to validate). Capacity upgrade sets max number; unused allowance forfeited. Restricted catalog, upgrades expand quantity/design/class capped Class 3. Baseline delay three turns, reducible by research. Any map edge, not interior, no enemy notification, arrive own turn and act immediately, normal detection. Independent new squad with selected leader and manual/AI status; not added to existing squads.

## Endgame and narrative transition

- Single dedicated research unlock enables optional initiation; no compulsory broad research prerequisites, minimum force/rep/time or automatic start. Player can rush it. Permanent irreversible commitment.
- Two paths: overthrow local TMC or support it by eliminating opposition. Knights Fortuna rebel-only; Privateers and SDI both eligible.
- Preset branching mission tree, roughly three missions per run as provisional scope. Existing contract interface, unique narrative briefings, branch by player decisions and mission outcomes. Partial failure may lead to harder authored variant; fixed enemy compositions regardless of player progression, strength or rep. Minimum success threshold per mission; some partial acceptable, failure immediate campaign defeat, no normal retries.
- Ordinary contracts unavailable and no skip; management/research/training/recruitment/repairs/recurring expenses continue between missions. Only mission completion advances turns. Modest predetermined rewards, normal costs and all four intelligence categories.
- Definitive victory/defeat, no postgame. Epilogue and campaign statistics (outcome, turns, contracts by outcome, credits earned/spent, enemies destroyed, friendly losses, personnel casualties). One ending canonical or mostly canonical for future narrative campaign; exact ending undecided.

## Faction 1 — The Magnate Confederacy (TMC)

- Nonplayable contract issuer. Interstellar corporate confederacy founded/funded by galaxy's largest corporations to keep communications, shipping and commerce safe, stable and profitable; standards, policing, mediation of corporate conflicts.
- Local TMC deteriorated into aristocracy, recently repelled large-scale invasion; retooling for large-scale combat operations and growing incompetence contributed to instability. Every other faction has defined stance toward TMC.
- Solid cost-efficient mechs, heavy artillery, inflexible and inefficient at deploying small forces, highly specialized squads vulnerable in chaotic engagements. Exact catalog and doctrine numbers deferred.

## Faction 2 — Knights Fortuna

- First playable and primary development focus. Anti-corporate rebels founded by former TMC special forces; not a corporation. Romantic Lady Gawain fights for independence from TMC/all corporate overlords, personally pilots Lancers; possible endgame appearance. At odds with nearly all other factions.
- Small classes/intelligence strengths, cannot lease or buy external mechs. Internal larger designs rearmed noncombat platforms, inferior conventional or highly specialized (e.g. covert underwater traversal possible); quality conventional designs mainly enemy recovery. Class 2 often sacrifices survivability, relatively inexpensive losses. All faction Class 2 unlocks top-of-line. Starts no Class 3; early Class 3 unlock not major combat upgrade. Competent pilot pool/upgrades often better early investment, player's choice.
- Risk-taking but favor ejection. Optional basic SERE training requires one free qualification slot under the normal capacity rules and improves return/survival. There is no additional rank requirement. Campaign/tactical intel strengths: better starting intel, early advanced Intelligence research, specialized recon mechs/sensors and pilot assessment training. Secondary EWAR.
- Off-map defining covert reinforcements, minimal early unlock, see general rules. Drone resupply ammo/light repairs; limited map-wide EWAR affects all entities including friendly (most EWAR mech-mounted); callable shootable scout drone limited energy.
- Standard economy; cheaper pilot recruitment/training only if later balance warrants. Rebel-only endgame.

## Faction 3 — Reinhard's Privateers

- Second playable, pirate faction grew in greater system war, did favors for TMC and seeks legitimacy; named for Reinhard. Both endgames. Aggressive reckless eccentric design philosophy, specialized Class 3 with surprising varied abilities. Starts one understated general-purpose Class 3 with retrieval ability; better less eccentric conventional platforms from leases/capture.
- Pilots delay ejection in close engagements against similarly compromised enemies only, otherwise standard survival assessment. Defining strengths battlefield salvage/recovery, field engineering and demolition. Upgrades salvage efficiency (usable worse condition), technology extraction, rapid retrieval, refurbishment (lower restoration cost; all funded repairs still one turn). Field engineering fully restores damaged/disabled components with finite capacity.
- Weak intel makes bombardment harder to place. One-time wide-area heavy bombardment may start fires and leave smoke pockets; similar smoke-only bombardment. Swarm fast remote Class 1 explosive quadrupeds.
- Provisional concepts only: Class 2 oversized cone scatter cannon against multiple Class 2 or smaller, lacks passive radar detector; Silent Running toggle silent movement, reduced max AP, half radar signature, +1 energy generation. Names/designs/stats not locked.
- Standard economy.

## Faction 4 — Stability Defense Inc. (SDI)

- Third/final initial playable. Secretly established by local TMC as nominally independent paramilitary to develop EWAR forbidden by greater TMC even internally, plausible deniability against outside-system investigation. Scrappy underdeveloped except exceptionally strong EWAR.
- Generalist mediocre conventional mechs, EWAR across classes, no class specialization. Sensor, communications, targeting, energy, countermeasure and deception capabilities; many effects affect friendly as well as enemy.
- Wheeled vehicles (fast predictable exposed routes) and extremely fragile Class 1 human infantry fireteams. Reuse modular limbs/modules named for member roles/equipment, not separate individual soldier entities. Deploy from carrier vehicle/mech, independent after deploy, reboard and redeploy; slot exemption as above. Persistent infantry personnel management deferred/unresolved.
- Off-map electronic blackout temporary battlefield-wide sensor disruption, comms jamming, electronic deception, energy interference, countermeasure support and conventional attack helicopter (no energy generation). Conventional artillery more accurate/less destructive than Privateers, potentially more uses; details open.
- Cannot lease TMC designs. More TMC contract offers and higher payment from TMC (issuer frequency, not mission-type bias). Otherwise standard economy; both endgames.

## Faction 5 — Vector Electronics (VE)

- Nonplayable founding TMC corporation, once respectable now seedy revenue streams, advanced electronics/radar and technology supplier to TMC. Benefits from local instability/incompetence generating demand, opportunistically supportive. Occasional covert contracts against TMC; surveillance/recovery less frequent.
- Expensive advanced designs, no class specialization; tech demonstrators not necessarily optimized for combat, components particularly good radar (future customization). Often energy weapons, high generation, long-range precision direct fire and guided missiles exploit radar without visual. Cautious skirmishers withdraw early, reposition/reengage. Poor armor relative cost, vulnerable EWAR/close sustained combat; some designs specific EWAR hardening/mitigation. No offensive prohibited EWAR.
- Satellite Comms: entire terrain knowledge, temporarily reveal enemy Class 4+ (terrain reveal persistence detail open). Guided Missile Strike: precision designated contact. Burn Through: temporarily mitigate team-wide EWAR. Signals Intel: reveal location of one random enemy squad leader actively sharing intel for one turn.

## Faction 6 — Sherman Metallurgical (SM)

- Nonplayable old-money metals processing, founding TMC corporation. Openly criticizes local aristocracy/incompetence and ignores authority but rarely fights; stability means profit, supports original institution.
- Heavy armor, mostly Class 3+ some Class 2, ballistic weapons, slow deliberate advance; movement a commitment. Team-level ammo/logistics assessment advance/hold/withdraw, ammunition timer, disruptable resupply. Moderately armored logistics vehicles often wheeled; non-wheeled option. Expensive deployment, relatively cheap repairs.
- Relief Column: announced convoy of wheeled vehicles scaled to starting force, two resupply to one escort. Artillery Support: conventional identical SDI, explosive/smoke. Resupply Station: stationary destructible entity at map edge or military base tile, resupplies individual mechs and vehicles. Emergency Recovery: dedicated physical recovery vehicle; all classes recoverable, class difference central to penalty, specialist much less penalty.

## Faction 7 — Biological Weapons (BW)

- Nonplayable, never issues contracts. Mostly biological bioengineered alien bugs introduced by invading army, keep growing after invasion repelled; new TMC concern, elimination/root-out contracts. Reuse mission structures/AI with different choices.
- Aggressive close-range swarm/flank numerical advantage, sacrifice small organisms preserve large, few specialists. Standard cap for Class 2+, frequent spawning from map edges/nests/specialized mobile organisms depending mission. Class 1 exempt, never radar, limited lifespan and performance benchmarking required.
- Energy metabolism, most attacks unlimited ammo, specialized finite biological ammo/spawn capacity. Most cannot repair, few regenerate. Entirely EWAR immune, lower radar signature relative size, Class 1 none. Bite and acid spit degrade armor like Lancer HE; no artillery. Superior off-road movement, little/no road benefit. No salvage/research/components/inventory.

## Saves, content and modding

- One local campaign, autosave entering management and one manual save slot, both export/import; no midbattle saving. Abandon battle returns last save, changes since save discarded, not a mission failure.
- New campaign clears both slots after confirmation and export opportunity. Import another campaign validates first, asks confirmation and gives export opportunity/cancel, clears both, imported as manual and autosave on management entry. Reject corrupt/incompatible without overwrite, clear explanation. Versioned format; backward compatibility not required during development, migration deferred to stable release.
- Official content primarily CSV, bundled with standalone offline game. Import/export mechs, limbs, modules, factions and supporting relationships/templates; players can edit/replace official CSVs or use separate custom content directory. Custom additions and matching-ID overrides supported. Same loader/validator. Stable IDs and schema versioning; exact schema, override order and pack dependency resolution to determine during implementation.
- Python implements mechanics; CSV exposes existing programmed capabilities wherever practical (weapons, sensors, mobility, equipment, support, faction bonuses, AI doctrine). New mechanics still require programming. No faction/design hardcoding where reusable capabilities suffice.
- Save snapshot of loaded validated content definitions at campaign start, exported with save; subsequent CSV edits/removal/official updates do not alter existing campaign. New campaigns use currently loaded content. Snapshot does not freeze executable mechanics; code compatibility governed by save version.
- Custom playable/nonplayable factions can define identity/lore, starting roster/credits/inventory/capacities, design/research/access, relations, contract preferences, AI doctrine/squad templates, bonuses, support and existing endgame eligibility. Same structures official/custom; new programmed mechanics and wholly new authored endgame narrative out of initial mod scope.
- Invalid custom pack rejected in entirety; valid content continues; dependent packs validated to avoid broken references. Readable errors with filename, row, field and reason. Official invalid-content fallback and precise packaging layout not finalized. Standalone offline distribution with bundled CSVs, no server/Excel requirement; Windows packaging method to verify.

## Development roadmap

1. Tactical foundation stabilization.
2. CSV catalogs/import/export and modding.
3. Standard missions/objectives.
4. Persistent campaign management.
5. Personnel progression.
6. Research, intelligence and procurement.
7. Faction and catalog expansion.
8. Branching endgame.
9. Balance, performance, verification and polish.
10. Optional full mech customization.

Prioritize a playable Knights Fortuna campaign loop before broad faction expansion. Phases can overlap for dependencies; implement first Raid/Assault integration before all mission types are finished. See TODO.md for actionable backlog.

## Open implementation and balancing decisions

Detailed mech/component designs and names, starting roster/cost numbers, exact thresholds and formulas, all project/skill/trait catalogs, mission variants and support charges, specific AI doctrine values, detailed schemas/load precedence and exact endgame content remain open. Provisional examples are not fixed content. No difficulty setting; faction, reputation and player choices shape difficulty. Future narrative campaign and fourth playable faction outside initial scope.

## Current gameplay (existing tactical baseline; not intended rules)
- Mechs have modular hulls, helms, legs, weapons and equipment; damage, ammunition, AP, MP, energy and role readiness affect effectiveness.
- Teams contain squads with leaders. Manual control and delegated AI coexist; at least one surviving friendly squad remains manual. Explicit player orders are retained.
- Procedural terrain includes roads, bridges, tunnels, rivers, mountains, forests, settlements and bases. Coordinates are [x,y]; map storage is [y][x].
- Visual and radar contacts, passive radar, sounds and unknown-source damage inform shared intelligence. Explored terrain is distinct from current observation.
- Direct fire and delayed artillery support multiple payloads. Flight times use match rounds, not squad handoffs. Smoke, fire, chaff and scouting flares affect the battlefield.
- Off-road formations aim for a seven-tile leader range and three to four tiles between nearest teammates, within a ten-tile tether. AI squads widen spacing after confirmed blasts and tighten after three quiet rounds. Road columns relax minimum spacing. Waiting is free and does not advance rounds.
- AI patrols, ambushes, attacks, retreats, reinforcement and artillery support coexist with standing orders. One reinforcement helper is requested for unfavorable or roughly equal engagements (90% force threshold); unrenewed requests expire after two rounds.
- Presence estimates use 5x5 regions, observation snapshots, three movement steps per round, 12-round evidence lifetime, 64 evidence records per team and 0.82 per-round strength decay. Scores are suspicion, not probabilities. Normal patrols search distinct suspected regions when the team is out of combat.
- Raid Military Base is a key integration scenario: randomized map of at least 100x100, two attacker squads and three defender squads, fixed guard and road patrols. The briefed base footprint is known. Occupy it through the enemy response, then extract survivors or eliminate opposition. Eliminating defenders before the hold completes fails the raid objective. Visual detection within 20 tiles of the base triggers persistent defender recall; radar alone does not.
- Battles resolve when a team has no active mechs. After-action reporting includes damage, losses and objectives.

Current tactical implementation details for observed groups, coordinated
attacks, formation spacing, and separate send and receive flags are maintained
in the [README](README.md#enemy-presence-estimates). The communications and
EWAR section above describes the intended campaign rules.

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
- campaign.py / ui/menu.py: strategic prototype, deployment menu and versioned JSON persistence; tactical handoff not yet implemented in reviewed source.
- tests/: regression tests; scripts.benchmark_maps and scripts.benchmark_presence: profiling.

## Engineering guardrails (implementation guidance)
- AI decisions should use observed or legitimately shared information, not hidden live enemy state.
- Debug overlays should not change simulation decisions or intelligence.
- Preserve player control, distinct mech roles, meaningful terrain and resource constraints.
- Keep order precedence explicit; emergency behavior and mission-specific rules should be tested against standing and player orders.
- Prefer specialized modules and reusable catalog factories over scenario-specific duplication.
- Use deterministic seeded tests for simulation changes; profile before expanding map sizes.
- Record new confirmed design decisions here and actionable work in TODO.md.


## Verification

Run `python -m unittest discover -s tests` and, for scaling changes, `python -m scripts.benchmark_maps --sizes 100 200 300` and presence benchmarks. The existing implementation summary is based on static source review, not a fresh test run. This consolidation changes documentation only.
