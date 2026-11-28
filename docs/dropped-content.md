# Content dropped in the 2026-11-28 simplification

The site is moving towards two formats: observatories and analyses of
regional mobility (Mobilito-style), and argued blog posts explaining our
positions.  The 27 articles below did not fit that image and were dropped
(`DROPPED` in `tools/export/export.py`).  Their text stays in the Django
dump and in git history before this change; their old URLs redirect.

## By theme, with blog potential

### Positions on urban mobility (2021 "Grande Mobilité" series)

These are the most useful.  All were written in 2021, are short, cite
dated figures and read as brochure copy, but each holds an argument worth
rewriting and sourcing afresh.

| Article | Argument | Blog? |
|---|---|---|
| `la-petite-mobilite` | Walking is a mode in its own right and a universal right; design for the most vulnerable ("the 8-year-old test"). | **Yes**: "Nous sommes tous piétons".  The clearest position text of the lot. |
| `hierarchie-transport` | Plan streets in order of vulnerability: walking, cycling, public transport, then cars; separating flows reduces conflicts and lost time. | **Yes**: a core position.  Fold `conflit-pieton-velo-voiture` into it. |
| `climat-mobilite` | Transport is the largest emitting sector; the electric car is not the answer; one daily car trip switched to cycling saves about 0.5 t CO2 a year. | **Yes**, as a data piece: needs current CITEPA/SDES figures and the source study rechecked. |
| `ville-dynamique-compacte` | Short car trips (INSEE: 42% of 1 km commutes by car), density and zéro artificialisation nette, bike parking rules for new buildings, siting employers near transport. | **Yes**: suits a regional analysis (short-trip share by commune). |
| `espace-public-notre-lieu-de-vie`, `partage-espace-public` | Calmer streets: 30 km/h zones and pedestrian areas (Ljubljana, Bilbao, Spain's 30 km/h decree), pedestrian plan, street clutter. | Maybe: one post on "la ville à 30" with current evidence.  The two overlap heavily. |
| `conflit-pieton-velo-voiture` | Enforcement, the image of cyclists, a "soft mobility officer" as in the Netherlands. | No on its own; material for `hierarchie-transport`. |
| `signaletique-velo-pieton` | One wayfinding scheme for all modes (number bike routes after tram lines), Strasbourg's Vélostras, missing bike + train information. | Maybe: concrete and checkable, could be an observatory-style look at signage on Nantes's RAC network. |

### Pont Saint-Mihiel campaign (2021)

`pont-saint-mihiel`, `-plus-quun-pont`, `-velorution`, `-velorution-mars`,
`-plus-de-velos-que-de-voitures`, `-les-bouchons-arrivent`,
`-conflits-dans-la-piste-cyclable`, `-voitures-qui-mettent-en-danger`.
Campaign updates and calls to sign a petition, superseded by
`pont-saint-mihiel-victoire` (kept, and the redirect target).

Blog: **maybe one retrospective**, on induced traffic, with the bridge as
the case: the reopening to cars added congestion, and a 30-minute count on
23 March 2021 saw some 200 cyclists and hundreds of pedestrians against
80 cars.  The count is the kind of evidence an observatory produces.

### Opération piéton (2022 photo contest)

`operation-pieton`, `-44`, `-en`, `-participer`.  An event that is over;
the submission form was already gone.  Blog: no.

### Volunteering and membership

`benevolat-membre-ca`, `benevolat-operation-pieton`,
`benevolat-vision-mobilite`, `benevole-redaction-relecture`,
`benevole-reseaux-sociaux`, `devenir-ambassadeur`.  Recruitment pages for
missions that no longer run; `devenir-benevole` stays as the single entry
point.  Blog: no.

### Vélopolitain

`a-propos-du-velopolitain`: why the Vélopolitain observatory exists
(Nantes Métropole adopted a cycling plan in 2021 with no way to track it),
then a membership appeal.  Blog: no, but its first half is the rationale
for any observatory and belongs on an observatory page.  Its claim that
cycling infrastructure costs under 1% of road infrastructure needs a
source before reuse.

## Pages not reachable from the home page

Crawling internal links from `/` reaches 15 of the 194 built pages: the
home page, its lead story and the four project launchers with the pages
they link to, and the nav and footer pages.  Everything else is reachable
only by direct URL, search engines or old links.  (The six other pages
reachable before this change were all dropped.)

- **Section lists**: `/articles/`, `/communiques/`, `/lettres/`,
  `/petitions/`, `/questionnaires/`, `/presse/`.  Nothing links to any of
  them, so every archive below is orphaned.
- **Articles (22)**: `2021-regionales`, `cp-deux-mandats-deux-classements`,
  `cp-lgv-grand-ouest`, `cp-ligne-johanna-rolland`,
  `cp-mobilite-regionale-en-avril-2022-enjeu-climat`,
  `cp-observatoire-velopolitain-2021-07-06`, `faire-un-don`,
  `guide-visuel-mobilitains`, `index`, `infrastructure-velo-pieton`,
  `intermodalite-velo`, `ligne-johanna-rolland-gare-bourse`,
  `ligne-johanna-rolland-pour-plus-de-mobilite-x3`,
  `ligne-johanna-rolland-saint-nazaire-redon`,
  `mobilite-securite-et-pouvoir-dachat-et-le-rn`,
  `nantes-pays-de-la-loire-mobilite-2050`, `notre-histoire`,
  `recours-gracieux-2022-11-ile-de-nantes`, `reseau-regional`,
  `reseau-transports-velo`, `rural-mobilite`,
  `une-meilleure-mobilit-pour-le-climat`.
- **Press releases (14)**: all of `/communiques/*`.
- **Newsletters (5)**: all of `/lettres/*` except `inscription`.
- **Petitions (11)**: all of `/petitions/*`.
- **Surveys (7 surveys, 114 responder pages)**: all of `/questionnaires/*`.
