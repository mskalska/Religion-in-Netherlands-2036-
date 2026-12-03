# AI-Use Log: Religion in the Netherlands 2036 forecast

Dec 3, 2026 · Mariia Skalska

Assignment: forecast believing, belonging and practice to 2036 for one European country from the joint EVS/WVS trend file, with a range, a back-cast self-test and a one-page scenario for a general reader.

*One continuous session, so item 2 lists every prompt in order rather than a single exchange.*

## 1. Tool / tier / date

Claude (claude.ai, model Claude Opus 5.5), \[plan: Pro Paid\]. 3 December 2026, one session in two parts (about 01:48–02:00 and 10:14–11:30 Kyiv time). Claude worked in its cloud workspace: it ran Python on the uploaded data, searched the web for official Dutch statistics and fieldwork documentation, and produced a GitHub-ready code package. It also wrote this log in Claude Docs, using my earlier AI-use log as the template.

## 2. Exact prompts used (verbatim, in order)

Typos are left as typed. The first prompt came with the uploaded data file.

1. “\[uploaded F00011409-Trends\_VS\_1981\_2022\_sav\_v4\_1.zip\] Question: What will religion in Europe look like in 2036 — who will believe, who will belong, and who will practice?

   Data: the joint EVS/WVS file (free after registering with GESIS or WVSA). Choose one European country (Denmark if it fits the criteria) other than Poland with at least three survey waves.

   What you build:
   1. A small system (code or notebook for Github) that calculates believing, belonging and practice by birth cohort and by wave.
   2. A forecast of each of the three dimensions to 2036, with a range (not a single number).
   3. A self-test: use your system to "predict" a past wave you already have (a back-cast) and show how close it gets.
   4. A one-page scenario for a general reader: what religion in your country will look like in 2036, and why.”
2. “what if the change will align with durkheim paradox that nothing will change, can you include it also in the work and compare it to other numbers”
3. “i want you to make sure, that all of your tables include n, SE, CI and the actual number from the source”
4. “can you also proofcheck that your method of calculating the data works by checking the past waves. make it into a separate file for github, but there's no need to include it into the scenario.md”
5. “are there any big outliers i should know about, maybe there were years in the netherlands (that you used) where not the entire nation was askeed”
6. *(answering the AI’s question whether to update the scenario page to the corrected ranges)* “yes”
7. “create an AI-use log (required), with four elements:
   - tool, tier and date;
   - your exact prompts, verbatim;
   - what you did with the AI's output, and why;
   - at least one claim checked against a named source.

   include my full name Mariia Skalska\
   use this doc as a template @https://claude.ai/artifact/6Bsbcp464v7QNTaLE65Z2a”

## 3. What I did with the output

Not a single accept/reject. Each of my follow-up prompts tested or extended the first result, and two of them changed the headline numbers.

- **Accepted a substitute country, with the reason on record.** Denmark is not in the file I uploaded: it is the WVS-only trend file, and Denmark was surveyed only by the EVS. The AI chose the Netherlands (waves 2006, 2012, 2022) as the closest match and documented how to rerun the code for Denmark with the EVS file.
- **Accepted a correction for a faulty wave.** The AI found that 2012 belonging in the WVS (34%) was 17 points below the official CBS figure (52%), and gave that wave-item its own correction in the model. I kept this because the README shows that the headline barely depends on it (25.2% vs 25.4%).
- **Added the Durkheim “nothing changes” scenario (prompt 2).** I wanted stability compared with the forecast. The AI added it as a separate scenario with a back-test showing that “nothing changes” would have overstated 2022 belief by 14 points if predicted in 2006.
- **Required n, SE, 95% CI and source figures in every table (prompt 3).** This exposed a model weakness: for people born around 2002 it predicts 16.5% belonging, while the 2022 survey shows 35.3% (n = 51). It is now listed as a caveat.
- **Asked for validation on past waves (prompt 4), which changed the forecast ranges.** The arithmetic checked out (9 of 9 source counts, 60 of 60 population bands). But across 189 tests in 19 countries, the model’s “80% range” held the real value only 19% of the time. I accepted wider, calibrated ranges (believing 8.5–45.2%, belonging 10.4–50.9%, practice 3.3–23.3%) and kept the validation out of the scenario page, as I had asked.
- **Checked who was actually surveyed (prompt 5).** Every Dutch wave was in Dutch only and under-covered people aged 80+. 2012 came from the LISS online panel, and a quarter of the 2022 sample were 2012 panel members. These points went into VALIDATION.md and the README caveats.
- **Approved the update to the scenario page (prompt 6).** Because “nothing changes” now falls inside the calibrated ranges, the scenario no longer says it is ruled out.

I used the code, tables, charts and wording as produced, apart from the changes above. The final package is a GitHub-ready folder with README.md, SCENARIO\_2036.md, VALIDATION.md, run\_all.py, validate.py and tests.

## 4. One claim I checked

**Claim:** the AI stated that the 2012 Dutch WVS wave was not a fresh face-to-face survey, even though the data file codes it as “face-to-face”. It said the 1,902 respondents came from CentERdata’s LISS panel in December 2012, with one adult per household plus an extra sample of immigrants.

**Source checked against:** IHSN Central Data Catalog, [World Values Survey 2012, Wave 6 — Netherlands (NLD\_2012\_WVS-W6\_v01\_M)](https://datacatalog.ihsn.org/catalog/9047), with the `MODE` and `S020` variables in Trends\_VS\_1981\_2022\_Spss\_v4\_1.sav for comparison.

**Result:** the catalogue entry gives a sample size of 1,902 and names the CentERdata LISS Panel as data collector. It dates fieldwork to 1–31 December 2012 and describes one randomly selected adult per panel household plus an additional sample of immigrants. The trend file codes all 1,902 interviews as face-to-face, so the claim holds and the file’s mode code is wrong for this wave.
