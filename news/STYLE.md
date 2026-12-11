# Narration style: Nowości ze świata AI (rules from Kamil's reviews, 2026-12-11)

Voice: Kamil talking to a friend who asked "what happened in AI this month". Informative, but light.

## Structure
- Intro: "Cześć, tu AI Kamila Jana…", the month, the hottest topics named one by one as they appear on screen, "i dużo więcej", Poland first then the world, "Zapraszam do oglądania. Jedziemy."
- Blocks: Polska -> pieniądze -> modele -> dla każdego -> bezpieczeństwo -> branża miesiąca -> ciekawostka -> kalendarz ("na co czekamy w grudniu": dates and open matters, no predictions to "settle" next month; a news channel is not a market forecast).
  Announce a block the way people do: "Teraz powiedzmy o modelach…". Never "koniec bloku" while one more story of that block follows.
- Poland first (we talk to Poles, in Polish): what HAPPENED in Poland is a story in the Polish block, whatever its topic
  (a Polish scam report, a Polish court, the Polish army). Inside the Polish block the order follows the same topics as the
  world part (law -> state/security -> tech -> numbers -> warning), with bridges ("Z sądu przenosimy się do wojska").
- A world story with a Polish angle stays in the world block and gets one "a u nas…" sentence (ChatGPT Wallet + the
  Visa / PKO BP pilot). It is not a separate Polish story and is not repeated in the Polish block.
- Test: "czy to wydarzyło się w Polsce?" yes -> Polish block; no, but it touches Poles -> world block + "a u nas".
- Only the month's news (month_gate.py). Anything older needs a stated reason in `outside_month`.

## Conclusions (wnioski): when
- At the END OF A BLOCK, one or two sentences, when the block's stories add up to something ("ludzie są do przodu, a firmy się rozglądają").
- After a story that changes what a viewer should DO (money, security, law): what to do, said plainly ("Na dziś wystarczy spisać…").
- Not after every story. A plain report with no consequence for the viewer ends on its last fact.
- Never with a label. No "Wniosek:", "Co z tego dla Was?", "Dla kogo to ważne:", "Cena:". Say it: "Także…", "No i…", "Czyli…", "A więc jeśli…".

## Questions to viewers: when
- Only on stories people FEEL strongly about: own money or card (AI paying), own voice or face (deepfakes, cloning), jobs, kids, privacy.
- Base: the story touches the viewer personally and has no single right answer.
- At most 2-3 per episode; one short question plus Kamil's own leaning ("ja mam mieszane uczucia"), then "piszcie w komentarzach".
- Never on tragedies, lawsuits about harm to people, or anything where a question would sound flippant.

## Digressions
- One small aside per story at most, in Kamil's register ("kurde", "sami wiecie, jak to jest", a joke about three espresso machines).
- The aside never changes a fact.

## Words and the voice
- Run the humanizer checker on the narration; zero hard tells except Kamil's own words ("Jedziemy!").
- Polish letter-by-letter acronyms are spelled in tts.py SPELLED (HR = "ha er"). Add new ones there, not in the script.
- Names are checked by ear (voice_check.py); respelling names made them worse (voice/lex_result.txt).

## Sources on screen
- Several sources for one story: show the MOST TRUSTED one that records (the company, regulator or court itself, then the outlet that broke it, then aggregators). Check with `node source_probe.mjs <dir> <urls…>`.
- A card instead of the page is the last resort, only when no source records.

## Blocks grow with the news (Kamil 2026-12-11)
- Pick stories by strength first (reputable publishers per story), blind to blocks; then place them: `python3 blocks.py plan collect/*.json --month YYYY-MM`.
- A strong story that fits no block is never dropped: it shows as NEW BLOCK CANDIDATE. Accept with `python3 blocks.py add <id> "<Name>" kw1,kw2`, or place it in an existing block.
- The block list lives in ~/Dane/nowosci-ai/blocks.json (data, not code). Blocks with no story for 3 months are reported as dormant, not deleted.
- After publishing: `python3 blocks.py plan … --record` (next to `month_gate.py record`).
- November 2026 result: robots (Amazon Ring 7 publishers, Meta humanoid 3, Amazon home robot 2) and outages had no block.
