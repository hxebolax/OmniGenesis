# Specification compliance matrix

Real status of each section of the master specification as of version 0.1.0. The original scope does not change: what is not done remains a goal.

## How to read the status

- **Implemented**: it has real logic, is integrated and has passing automated tests.
- **Partial**: it works in part; what is missing is stated.
- **Pending**: not done.
- **Blocked**: it cannot be completed without something external, such as a manual test.

"Test" names the file in `pruebas` backing it. A passing automated test is not the same as having checked it with a real screen reader.

## Acceptance criteria A to L

| Criterion | Status | Backing |
|---|---|---|
| A. Colony, supplies, interrupted route and recovery | Implemented | `test_logistica.py`, criterion A |
| B. A technology requires research and industry and creates no facilities | Implemented | `test_tecnologia.py` and `test_infraestructura.py`, criterion B |
| C. Adaptation with trade-offs and environmental change | Implemented | `test_biologia.py`, criterion C |
| D. An insufficient ship does not complete the mission and it is explained | Implemented | `test_misiones.py`, criterion D |
| E. A treaty changes relations and trade; breaking it leaves a trace | Implemented | `test_diplomacia.py`, criterion E |
| F. The governor respects budget, permissions and priorities | Implemented | `test_automatizacion.py`, criterion F |
| G. Changing era keeps entities without duplication | Partial | Aggregation into domains tested in `test_dominios.py`; the biological-to-social transition is implemented in `sistemas/eras.py`, but its own test (`test_eras.py`) is pending |
| H. Saving and loading keeps the state; determinism | Partial | Round trip and hash in `test_cimientos.py`; determinism tested per system; the replay test of a full campaign is missing |
| I. A player without sight can do everything with the keyboard | Partial and blocked | Both interfaces are tested with simulated keys (`test_interfaz_hablada.py`, `test_interfaz_nativa.py`) and every order has a screen (`test_vistas_a.py`, `test_vistas_b.py`, `test_vistas_c.py`); the manual test with NVDA and JAWS is missing |
| J. An invalid mod is rejected with a diagnosis | Implemented | `test_cimientos.py`, `test_gestor_mods.py` |
| K. Peaceful game up to interstellar; local defeat recoverable | Partial | Recovery tested in `test_conflictos.py` and `test_colonizacion.py`; the full peaceful campaign is not demonstrated yet |
| L. Responsive interface and reviewable notices | Partial | Notices with history and filters implemented; long tasks in threads; latency with large universes is not measured |

## Sections 1 to 3: mission, references and vision

| Requirement | Status | Backing |
|---|---|---|
| A game implemented, not just proposed | Partial | The game starts and is playable; balance being tuned |
| Reference traceability matrix | Implemented | `TRAZABILIDAD.md`, with the note that the sources were not consulted |
| Persistent game with no restarts | Implemented | `sistemas/eras.py` |
| Several starting points | Implemented | `creacion.py`; advanced starts need polishing in space eras |
| Local defeat is not the end | Implemented | `sistemas/victoria.py`, `test_vistas_b.py` |
| No single path and no mandatory humanoid species | Implemented | Alternative era routes; aquatic, aerial, synthetic and exotic species in the data |

## Section 4: eras

| Era | Status | Note |
|---|---|---|
| Cosmogenesis and abiogenesis | Implemented | `test_biologia.py` |
| Biological evolution | Implemented | `test_biologia.py` |
| Primitive societies | Partial | Systems implemented; pace being tuned |
| Ancient and medieval | Partial | Systems implemented; balance tested in one scenario only |
| Industrialization | Partial | Content and systems present; campaign not demonstrated end to end |
| Contemporary | Partial | Same |
| Orbital | Partial | Missions, satellites and orbital debris tested per system |
| Interplanetary | Partial | Colonies, habitats and terraforming tested per system |
| Interstellar | Partial | Probes, generation ships and contact tested per system |
| Galactic | Partial | Sectors, megastructures and federations tested per system |
| Intergalactic | Partial | Domains, delay and divergence tested per system |
| Transcendence | Partial | Ascension paths tested per system |

Common to all: transition conditions are declared in data with alternative routes and fallback. What is missing is showing with an automatic campaign that every era is reachable, and a verifiable test scenario per era.

## Section 5: cross-cutting systems

| System | Status | Backing |
|---|---|---|
| 5.1 Universe and cartography | Implemented | `test_universo.py`, `test_exploracion.py` |
| 5.2 Biology and population | Implemented | `test_biologia.py`, `test_poblacion.py` |
| 5.3 Ecology | Implemented | `test_ecologia.py` |
| 5.4 Economy | Implemented | `test_economia.py`, with conservation over a hundred turns |
| 5.5 Infrastructure | Implemented | `test_infraestructura.py` |
| 5.6 Science and technology | Implemented | `test_tecnologia.py`; costs across branches to be aligned |
| 5.7 Society and politics | Implemented | `test_politica.py` |
| 5.8 Diplomacy | Implemented | `test_diplomacia.py` |
| 5.9 Exploration | Implemented | `test_exploracion.py` |
| 5.10 Engineering and space transport | Implemented | `test_ingenieria.py`, `test_misiones.py` |
| 5.11 Conflicts | Partial | `test_conflictos.py`; the screen to direct battles round by round is missing |
| 5.12 Colonization | Implemented | `test_colonizacion.py` |
| 5.13 Megastructures | Implemented | `test_megaestructuras.py` |
| 5.14 Crises and resilience | Implemented | `test_crisis.py` |
| 5.15 History and narrative | Implemented | Chronicle, procedural names and export; `test_vistas_c.py` |

## Section 6: artificial intelligence and automation

| Requirement | Status | Backing |
|---|---|---|
| Agents with goals and partial information | Implemented | `test_ia.py`, with a test that it does not use the unknown |
| Declared bonuses | Implemented | `creacion.descripcion_dificultad` |
| AI in every system | Partial | AI colonization, megaprojects and legislation being integrated |
| Delegation with limits, preview and history | Implemented | `test_automatizacion.py` |
| No external generative AI services | Implemented | None is used |

## Section 7: time and scale

| Requirement | Status | Backing |
|---|---|---|
| Engine decoupled from the interface | Implemented | `simulacion.py` |
| Turns, pause and advancing several turns | Implemented | `aplicacion.pasar_turno` |
| Automatic advance with speed | Pending | Option declared with no effect |
| Calendar with no overflow | Implemented | Python integers |
| Configurable interruptions | Implemented | `Motor.avanzar` |
| Optional victories | Implemented | `sistemas/victoria.py`, `victorias.json` |

## Section 8: accessibility

| Requirement | Status | Backing |
|---|---|---|
| Everything by keyboard and without graphics | Implemented | Tests of both interfaces |
| Native controls | Implemented | Native interface in `omnigenesis/wx` |
| Compatibility with NVDA and JAWS | Blocked | Requires the manual test in `PROTOCOLO_ACCESIBILIDAD.md`; not claimed |
| Hierarchical text explorer | Implemented | `vistas_universo.py` |
| Text technology tree with search | Implemented | `vistas_ciencia.py` |
| Notices with priority, grouping and history | Implemented | `vistas_general.py` |
| Voice, synthesis and audio separated | Implemented | Volume buses in `audio` |
| Configurable shortcuts | Partial | Configurable in the native interface; fixed in the spoken one |
| Tutorial and contextual help | Partial | Help on every option, the "What to do now" guide, narrated milestones and step-by-step tutorials (`aplicacion.tutoriales`, `test_pulido.py`); a guide per era is missing |
| Spanish and English localization | Partial | Mechanism and manuals ready; the translation of the game's texts into English is in progress |
| Automated tests of focus, names and commands | Partial | Keyboard review and interface tests; coverage to be completed |
| Manual protocol with real readers | Implemented as a document | `PROTOCOLO_ACCESIBILIDAD.md`; not executed |

## Section 9: architecture

| Requirement | Status | Backing |
|---|---|---|
| Python 3 with a documented version | Implemented | Python 3.15, `ADR.md` |
| Decisions in ADRs | Implemented | `ADR.md` |
| Separate layers and a core without interface | Implemented | `ARQUITECTURA.md` |
| Typing, Spanish docstrings and tabs | Implemented | `ruff` and review |

## Section 10: data, mods and editors

| Requirement | Status | Backing |
|---|---|---|
| Separate, validated content | Implemented | `datos.py`, `ESQUEMAS.md` |
| Declarative mods with dependencies and conflicts | Implemented | `test_cimientos.py`, `test_gestor_mods.py` |
| Accessible mod manager | Implemented | `aplicacion.mods` |
| No third-party code execution | Implemented | Mods are data only |
| Accessible editors | Partial | Editor in `omnigenesis/editor`, being finished |
| Saves with version and mods | Implemented | `persistencia.py` |
| Downloads with authorization and verification | Implemented | `test_actualizador.py`, `test_componentes.py` |

## Section 11: persistence

| Requirement | Status | Backing |
|---|---|---|
| Manual and automatic saving, and slots | Implemented | `sesion.py`, `persistencia.py` |
| Backup copies and recovery | Implemented | `test_cimientos.py` |
| Atomic writing and corruption check | Implemented | `test_cimientos.py` |
| Versioned migrations | Partial | Mechanism ready; there is no migration to test yet |
| Deterministic replay | Partial | `Motor.reproducir`; its campaign test is missing |

## Section 12: performance

| Requirement | Status | Backing |
|---|---|---|
| Aggregation and on-demand generation | Implemented | `universo.py`, `sistemas/dominios.py` |
| Measured budgets and reference profiles | Pending | `RENDIMIENTO.md` does not exist yet; there is only one loose measurement of about 2 ms per turn in an initial civilization |
| Cancellable heavy tasks | Implemented | `modelo.Tarea` |

## Sections 14 to 16: plan, tests and deliverables

| Requirement | Status | Backing |
|---|---|---|
| Backlog with priorities | Implemented | `BACKLOG.md` |
| Unit and integration tests | Implemented | `pruebas` folder |
| Long simulations | Partial | Per system; the long campaign is pending |
| Static analysis | Implemented | `ruff` |
| Documentation, manual, shortcuts and changelog | Implemented | `data/docs`, `README.md`, `CHANGELOG.md` |
| Windows distribution | Pending | The build tools exist; nothing has been built or run yet |
| Table of systems | Implemented | `SISTEMAS.md` |
