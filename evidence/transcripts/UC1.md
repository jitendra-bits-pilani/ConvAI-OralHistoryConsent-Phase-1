## UC1: Quotation clearance within / over the word limit
*Session `UC1-verify`, role `teacher`.* Slot filling in one turn, follow-up re-uses interview + audience (multi-turn context).

**Turn 1 - User:** Hi

```text
Hello! I'm the oral-history consent assistant. I can check whether a quote or clip can be used, show consent terms, record a narrator's withdrawal, and track clearance requests. What do you need?
```
<sub>intent=`greet` score=3.0 tool_status=`-` awaiting=`None` latency=37.8 ms check=PASS</sub>

**Turn 2 - User:** Can I quote 40 words from OH-2019-003 in a class handout?

```text
Decision for REQ-0004 - 40-word transcript quote from OH-2019-003 for teaching / classroom: **APPROVED**
Reasons:
  - Media 'transcript' is permitted.
  - Audience 'education' is permitted.
  - Quote length 40 words is within the 50-word limit.
[EXECUTED] Decision saved to the clearance register as REQ-0004 (checked against consent v1).
```
<sub>intent=`check_use` score=2.5 tool_status=`EXECUTED` awaiting=`None` latency=43.9 ms check=PASS (expects: 'APPROVED')</sub>

**Turn 3 - User:** what about 80 words?

```text
(Keeping the other details from your last request.) Decision for REQ-0005 - 80-word transcript quote from OH-2019-003 for teaching / classroom: **DENIED**
Reasons:
  - Quote of 80 words is over the short-quote limit of 50 words.
What you can do:
  - Trim the quote to 50 words or fewer and it can be re-checked.
[EXECUTED] Decision saved to the clearance register as REQ-0005 (checked against consent v1).
```
<sub>intent=`check_followup` score=3.0 tool_status=`EXECUTED` awaiting=`None` latency=42.9 ms check=PASS (expects: 'DENIED')</sub>

**Turn 4 - User:** ok and 50 words with her name?

```text
(Keeping the other details from your last request.) Decision for REQ-0006 - 50-word transcript quote from OH-2019-003 for teaching / classroom, credited named: **APPROVED**
Reasons:
  - Media 'transcript' is permitted.
  - Audience 'education' is permitted.
  - Quote length 50 words is within the 50-word limit.
[EXECUTED] Decision saved to the clearance register as REQ-0006 (checked against consent v1).
```
<sub>intent=`unknown` score=0.0 tool_status=`EXECUTED` awaiting=`None` latency=44.0 ms check=PASS (expects: 'APPROVED')</sub>

**Scenario result: PASS**
