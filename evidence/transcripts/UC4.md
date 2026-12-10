## UC4: Embargo, vague quote length and anonymity
*Session `UC4-verify`, role `researcher`.* Asks for a number when the user is vague; embargo date logic; anonymity condition.

**Turn 1 - User:** can I use a few lines from OH-2022-015 for my thesis?

```text
Consent limits are counted in words, so I need a number - roughly how many words is the quote?
```
<sub>intent=`check_use` score=2.5 tool_status=`-` awaiting=`quote_words` latency=34.6 ms check=PASS (expects: 'how many words')</sub>

**Turn 2 - User:** about 25

```text
Decision for REQ-0011 - 25-word transcript quote from OH-2022-015 for academic research: **DENIED**
Reasons:
  - Interview is under embargo until 2027-06-30.
What you can do:
  - Plan the use after 2027-06-30 and ask again.
[EXECUTED] Decision saved to the clearance register as REQ-0011 (checked against consent v1).
```
<sub>intent=`unknown` score=0.0 tool_status=`EXECUTED` awaiting=`None` latency=44.0 ms check=PASS (expects: 'embargo until 2027-06-30')</sub>

**Turn 3 - User:** what about in 2028?

```text
(Keeping the other details from your last request.) Decision for REQ-0012 - 25-word transcript quote from OH-2022-015 for academic research, use date 2028-01-01: **APPROVED WITH CONDITIONS**
Reasons:
  - Embargo ended on 2027-06-30.
  - Media 'transcript' is permitted.
  - Audience 'research' is permitted.
  - Quote length 25 words is within the 30-word limit.
Conditions you must follow:
  - Do not include the narrator's name or identifying details.
[EXECUTED] Decision saved to the clearance register as REQ-0012 (checked against consent v1).
```
<sub>intent=`check_followup` score=3.0 tool_status=`EXECUTED` awaiting=`None` latency=43.5 ms check=PASS (expects: 'APPROVED WITH CONDITIONS')</sub>

**Scenario result: PASS**
