# Reference traceability matrix

The specification asks to relate each reference to a mechanic, its implementation and its test.

## Note on sources

To write this matrix **no documentation of any of these games was consulted** and none of them was played during development. What is attributed to each one are design principles of general knowledge about the genre, not a study of the work. No code, texts, names, interfaces, art or sounds were taken from any of them. For rigorous traceability, each entry must be checked against the game's public documentation.

## How to read each entry

- **Principle**: the general design idea.
- **Implementation**: where it is in OmniGénesis.
- **Test**: the test file covering it.

## References

### Spore (2008)

- Principle: a single game that grows in scale, from cell to space.
- Implementation: biological and social phases with conversion without duplication, in `sistemas/eras.py` and `sistemas/biologia.py`.
- Test: `test_biologia.py`. The test of the full transition is pending in `test_eras.py`.

### The Universim (2024)

- Principle: managing population and planet with technological transition.
- Implementation: `sistemas/poblacion.py`, `sistemas/ecologia.py`.
- Test: `test_poblacion.py`, `test_ecologia.py`.

### Empire Earth (2001) and Empire Earth II (2005)

- Principle: historical continuity across many eras.
- Implementation: twelve data-declared eras, with conditions and fallback, in `herramientas/generar_eras.py` and `condiciones.py`.
- Test: pending in `test_eras.py`.

### Rise of Nations (2003)

- Principle: logistics, trade and resources as limits to expansion.
- Implementation: `sistemas/logistica.py`, `sistemas/economia.py`.
- Test: `test_logistica.py`, `test_economia.py`.

### Civilization: Call to Power (1999)

- Principle: institutions and settlements off the surface.
- Implementation: governments and laws in `sistemas/politica.py`; orbital, underwater and floating colony types in `sistemas/colonizacion.py`.
- Test: `test_politica.py`, `test_colonizacion.py`.

### Sid Meier's Alpha Centauri (1999)

- Principle: ecology that responds to industry, ideologies and transcendence as an open destiny.
- Implementation: `sistemas/ecologia.py`, interest groups in `sistemas/politica.py`, ascension paths in `sistemas/dominios.py`.
- Test: `test_ecologia.py`, `test_politica.py`, `test_dominios.py`.

### Civilization: Beyond Earth (2014)

- Principle: adapting to the planet and mutually exclusive technology paths.
- Implementation: habitability by traits in `universo.py`; the `excluye` field of technologies in `sistemas/tecnologia.py`.
- Test: `test_universo.py`, `test_tecnologia.py`.

### Stellaris (2016)

- Principle: species, governments, diplomacy, federations, crises and megastructures.
- Implementation: `sistemas/diplomacia.py`, `sistemas/crisis.py`, `sistemas/megaestructuras.py`.
- Test: `test_diplomacia.py`, `test_crisis.py`, `test_megaestructuras.py`.

### Distant Worlds: Universe (2014) and Distant Worlds 2 (2022)

- Principle: delegable automation and an economy with autonomous agents.
- Implementation: policies with budget and permissions in `sistemas/automatizacion.py`; private and cooperative sectors in `sistemas/economia.py`.
- Test: `test_automatizacion.py`, `test_economia.py`.

### Galactic Civilizations III, IV and Supernova (2015 to 2023)

- Principle: ship design and imperial management by sectors.
- Implementation: `sistemas/ingenieria.py`, sectors in `sistemas/automatizacion.py` and `sistemas/dominios.py`.
- Test: `test_ingenieria.py`, `test_dominios.py`.

### Endless Space (2012) and Endless Space 2 (2017)

- Principle: asymmetric factions and internal politics.
- Implementation: species with traits that give modifiers, in `sistemas/modificadores.py`; AI profiles in `sistemas/ia.py`.
- Test: `test_modificadores.py`, `test_ia.py`.

### Master of Orion II (1996) and Master of Orion (2016)

- Principle: colonization, research and space combat.
- Implementation: `sistemas/colonizacion.py`, `sistemas/tecnologia.py`, space combat in `sistemas/conflictos.py`.
- Test: `test_colonizacion.py`, `test_tecnologia.py`, `test_conflictos.py`.

### Sins of a Solar Empire II (2024)

- Principle: orbits, fleets and territorial control.
- Implementation: orbit status and orbital debris in `sistemas/misiones.py`. The game is turn-based, not real-time: see `ADR.md`.
- Test: `test_misiones.py`.

### Space Empires IV (2000) and V (2006)

- Principle: ships made of components with constraints.
- Implementation: `ingenieria.evaluar`, with mass, volume, power and heat.
- Test: `test_ingenieria.py`.

### Star Ruler 2 (2015)

- Principle: interdependent resources and colossal construction.
- Implementation: recipes with inputs and outputs in `sistemas/economia.py`; megaprojects in phases.
- Test: `test_economia.py`, `test_megaestructuras.py`.

### Aurora 4X (2004; 2020 edition)

- Principle: detailed sensors, physics, industry and logistics.
- Implementation: classic physics mode with delta-v and windows in `sistemas/misiones.py`; fog and sensors in `sistemas/exploracion.py`.
- Test: `test_misiones.py`, `test_exploracion.py`.

### Terra Invicta (2022)

- Principle: moving from contemporary civilization into space.
- Implementation: contemporary and orbital eras with their own conditions; launch missions.
- Test: `test_misiones.py`. The full campaign is pending in `test_campana.py`.

### Sword of the Stars (2006)

- Principle: species with different ways of traveling.
- Implementation: physics modes and alternative propulsion components in `sistemas/ingenieria.py`. There is no species-exclusive propulsion.
- Test: `test_ingenieria.py`.

### Stars! (1995)

- Principle: designing the species with advantages and costs.
- Implementation: traits with a variation cost and an energy cost in `sistemas/biologia.py`.
- Test: `test_biologia.py`.
