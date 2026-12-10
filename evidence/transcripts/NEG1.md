## NEG1: Invalid interview ID then recovery
*Session `NEG1-verify`, role `researcher`.* Graceful recovery from invalid input without re-asking other slots.

**Turn 1 - User:** Can I use OH-2019-999 audio for research?

```text
I can't find OH-2019-999 in the archive. Known interviews: OH-2017-009, OH-2018-002, OH-2019-003, OH-2020-011, OH-2021-007, OH-2022-015, OH-2023-020. Which one did you mean?
```
<sub>intent=`check_use` score=2.5 tool_status=`-` awaiting=`interview_id` latency=34.3 ms check=PASS (expects: "can't find OH-2019-999")</sub>

**Turn 2 - User:** sorry, I meant OH-2019-003

```text
Decision for REQ-0014 - audio from OH-2019-003 for academic research: **APPROVED**
Reasons:
  - Media 'audio' is permitted.
  - Audience 'research' is permitted.
[EXECUTED] Decision saved to the clearance register as REQ-0014 (checked against consent v1).
```
<sub>intent=`unknown` score=0.0 tool_status=`EXECUTED` awaiting=`None` latency=44.5 ms check=PASS (expects: 'APPROVED')</sub>

**Scenario result: PASS**
